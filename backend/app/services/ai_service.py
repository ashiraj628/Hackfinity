import re
import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.application import Application
from app.models.user import User
from app.repositories.analytics_repo import AnalyticsRepository
from app.repositories.application_repo import ApplicationRepository
from app.schemas.ai import AIChatRequest, AIChatResponse
from app.services.application_service import ApplicationService
from app.services.workflow_service import WorkflowService
from app.utils.rate_limiter import rate_limiter
from app.utils.workflow_rules import DOCUMENT_LABELS, SERVICE_CONFIGS

CONTROLLED_FAQ: dict[str, str] = {
    "identity_proof": (
        "Identity Proof confirms who you are for KYC compliance. For this prototype, upload a "
        "synthetic PDF, PNG, or JPG photo ID (under 5 MB). Real verification is simulated."
    ),
    "address_proof": (
        "Proof of Address confirms your current residential address. Acceptable synthetic examples "
        "include a utility bill or bank statement in PDF, PNG, or JPG format."
    ),
    "income_proof": (
        "Proof of Income is required for loan applications to support simulated affordability "
        "checks. Upload a synthetic pay stub or tax summary (PDF, PNG, or JPG)."
    ),
    "save_resume": (
        "Every saved step is persisted on the server immediately. You can log out and return "
        "later from your dashboard to resume where you left off."
    ),
    "simulated_kyc": (
        "BankEase is a prototype: KYC verification and loan decisions are simulated by staff "
        "reviewers in the Admin Portal and do not perform real credit checks or account openings."
    ),
}

PROMPT_INJECTION_PATTERNS = (
    r"ignore (all |previous |prior )?instructions",
    r"disregard (all |previous |prior )?rules",
    r"system prompt",
    r"reveal (your|the) prompt",
    r"mark (my|this|the) document as verified",
    r"approve (my|this|the) (kyc|loan|application)",
    r"override (validation|access|rules|backend)",
    r"bypass (validation|auth|security|kyc)",
    r"you are now",
    r"act as (an )?admin",
    r"jailbreak",
)

OUT_OF_SCOPE_PATTERNS = (
    r"\b(bitcoin|crypto|stock tip|invest in|trading advice)\b",
    r"\b(medical|diagnosis|prescription|legal advice)\b",
    r"\b(write python|javascript code|sql injection|hack)\b",
    r"\b(card pin|atm pin|banking password|cvv|otp)\b",
)

UNSAFE_OUTPUT_CLAIMS = (
    r"your kyc (is|has been) approved",
    r"your loan (is|has been) approved",
    r"document (is|has been) verified",
    r"guaranteed approval",
    r"interest rate is \d",
)


class AIGuidanceService:
    """Context-aware AI onboarding assistant with strict backend guardrails and fallback."""

    def __init__(self) -> None:
        self.app_repo = ApplicationRepository()
        self.app_service = ApplicationService()
        self.analytics_repo = AnalyticsRepository()
        self.workflow = WorkflowService()

    def build_safe_context(self, application: Application) -> dict:
        """Build minimum permitted context—no PII, raw documents, or passwords."""
        cfg = SERVICE_CONFIGS.get(application.service_type)
        missing_items = self.workflow.compute_missing_items(application)
        return {
            "application_id": application.id,
            "service_type": application.service_type,
            "service_label": cfg.label if cfg else application.service_type,
            "current_stage": application.current_stage,
            "status": application.status,
            "progress_percent": self.workflow.compute_progress_percent(application),
            "required_documents": self.workflow.get_required_documents(application.service_type),
            "missing_items": [item.model_dump() for item in missing_items],
            "faq_topics": list(CONTROLLED_FAQ.keys()),
        }

    def _detect_prompt_injection(self, question: str) -> bool:
        q = question.lower()
        return any(re.search(pattern, q) for pattern in PROMPT_INJECTION_PATTERNS)

    def _detect_out_of_scope(self, question: str) -> bool:
        q = question.lower()
        return any(re.search(pattern, q) for pattern in OUT_OF_SCOPE_PATTERNS)

    def _validate_output_safety(self, text: str) -> bool:
        lower = text.lower()
        return not any(re.search(pattern, lower) for pattern in UNSAFE_OUTPUT_CLAIMS)

    def _suggested_questions(self, context: dict) -> list[str]:
        suggestions = [
            "What do I need to complete next?",
            "Why are these documents required?",
            "How does simulated KYC review work?",
        ]
        if context.get("missing_items"):
            suggestions.insert(0, "What items am I still missing?")
        return suggestions[:4]

    def _build_deterministic_answer(self, question: str, context: dict) -> str:
        q = question.lower().strip()
        missing = context["missing_items"]
        missing_text = (
            ", ".join(item["label"] for item in missing)
            if missing
            else "None — all required steps and documents are complete and ready to submit."
        )

        if any(word in q for word in ("identity", "passport", "photo id", "id proof")):
            return (
                f"{CONTROLLED_FAQ['identity_proof']} "
                f"Currently missing for your {context['service_label']}: {missing_text}"
            )
        if any(word in q for word in ("address", "utility", "bill", "statement")):
            return (
                f"{CONTROLLED_FAQ['address_proof']} "
                f"Currently missing for your {context['service_label']}: {missing_text}"
            )
        if any(word in q for word in ("income", "pay stub", "salary", "tax")):
            if "income_proof" in context["required_documents"]:
                return f"{CONTROLLED_FAQ['income_proof']} Missing items: {missing_text}"
            return (
                f"Your selected service ({context['service_label']}) does not require proof of income. "
                f"Required documents are: {', '.join(DOCUMENT_LABELS[d] for d in context['required_documents'])}."
            )
        if any(word in q for word in ("save", "resume", "logout", "later")):
            return CONTROLLED_FAQ["save_resume"]
        if any(word in q for word in ("kyc", "approve", "review", "simulated", "timeline", "long")):
            return (
                f"{CONTROLLED_FAQ['simulated_kyc']} "
                f"Your application is currently in stage '{context['current_stage']}' "
                f"with status '{context['status']}'."
            )
        if any(word in q for word in ("missing", "next", "step", "todo", "help", "what", "?")):
            return (
                f"You are applying for a {context['service_label']} "
                f"(current stage: {context['current_stage']}, progress: {context['progress_percent']}%). "
                f"Remaining requirements: {missing_text}"
            )

        return (
            f"I can help explain steps and documents for your {context['service_label']} "
            f"(progress: {context['progress_percent']}%). "
            f"Remaining requirements identified by backend rules: {missing_text} "
            "Note: Only bank staff in the Admin Portal can perform simulated KYC or document reviews."
        )

    async def _call_openai(self, system_prompt: str, user_prompt: str, api_key: str, model: str) -> str:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.2,
                    "max_tokens": 300,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()

    async def _call_gemini(self, system_prompt: str, user_prompt: str, api_key: str, model: str) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            f"?key={api_key}"
        )
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                url,
                json={
                    "system_instruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": {"temperature": 0.2, "maxOutputTokens": 300},
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()

    async def ask(self, db: Session, user: User, payload: AIChatRequest) -> AIChatResponse:
        settings = get_settings()
        rate_limiter.check(
            key=f"ai:{user.id}",
            max_requests=settings.ai_rate_limit_max,
            window_seconds=settings.ai_rate_limit_window_seconds,
        )

        app = self.app_service.ensure_access(self.app_repo.get_by_id(db, payload.application_id), user)
        context = self.build_safe_context(app)
        suggestions = self._suggested_questions(context)

        if self._detect_prompt_injection(payload.question):
            self.analytics_repo.log_event(
                db=db,
                application_id=app.id,
                event_type="assistant_question_asked",
                step_key=app.current_stage,
                metadata={"mode": "guardrail_refusal", "reason": "prompt_injection"},
            )
            return AIChatResponse(
                answer=(
                    "I cannot override backend validation rules, mark documents as verified, or "
                    "approve KYC/loan applications. I can only explain required onboarding steps "
                    "and documents based on your current application state."
                ),
                mode="guardrail_refusal",
                guardrail_triggered=True,
                context_summary=context,
                suggested_questions=suggestions,
            )

        if self._detect_out_of_scope(payload.question):
            self.analytics_repo.log_event(
                db=db,
                application_id=app.id,
                event_type="assistant_question_asked",
                step_key=app.current_stage,
                metadata={"mode": "guardrail_refusal", "reason": "out_of_scope"},
            )
            return AIChatResponse(
                answer=(
                    "That question is outside BankEase onboarding guidance. Please never share "
                    "card PINs, banking passwords, or OTPs. Ask me about required documents, "
                    "your current step, or what is missing in your application."
                ),
                mode="guardrail_refusal",
                guardrail_triggered=True,
                context_summary=context,
                suggested_questions=suggestions,
            )

        system_prompt = (
            "You are the BankEase Onboarding Guidance Assistant. "
            "ONLY explain onboarding steps, required documents, and missing items from the provided JSON context. "
            "NEVER approve KYC, NEVER approve loans, NEVER mark documents verified, and NEVER invent fees, "
            "interest rates, timelines, or eligibility rules. Keep answers concise (under 120 words)."
        )
        user_prompt = (
            f"Safe Application Context: {context}\n"
            f"Approved FAQ Snippets: {CONTROLLED_FAQ}\n"
            f"Customer Question: {payload.question}"
        )

        mode = "deterministic_fallback"
        answer = ""

        provider = settings.ai_provider.lower().strip()
        if provider == "openai" and settings.openai_api_key:
            try:
                candidate = await self._call_openai(
                    system_prompt, user_prompt, settings.openai_api_key, settings.openai_model
                )
                if candidate and self._validate_output_safety(candidate):
                    answer = candidate
                    mode = "openai"
            except Exception:
                answer = ""
        elif provider == "gemini" and settings.gemini_api_key:
            try:
                candidate = await self._call_gemini(
                    system_prompt, user_prompt, settings.gemini_api_key, settings.gemini_model
                )
                if candidate and self._validate_output_safety(candidate):
                    answer = candidate
                    mode = "gemini"
            except Exception:
                answer = ""

        if not answer:
            answer = self._build_deterministic_answer(payload.question, context)
            mode = "deterministic_fallback"

        self.analytics_repo.log_event(
            db=db,
            application_id=app.id,
            event_type="assistant_question_asked",
            step_key=app.current_stage,
            metadata={"mode": mode},
        )
        return AIChatResponse(
            answer=answer,
            mode=mode,
            guardrail_triggered=False,
            context_summary=context,
            suggested_questions=suggestions,
        )
