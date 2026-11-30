from typing import Any
from fastapi import HTTPException, status

from app.models.application import Application
from app.schemas.application import MissingRequirementItem
from app.utils.workflow_rules import (
    DOCUMENT_LABELS,
    FORBIDDEN_SENSITIVE_FIELD_NAMES,
    PERSONAL_DETAILS_REQUIRED_FIELDS,
    SERVICE_CONFIGS,
    STEP_ORDER,
)


class WorkflowService:
    """Deterministic business rules for onboarding stages, validation, and progress."""

    def validate_service_type(self, service_type: str) -> None:
        if service_type not in SERVICE_CONFIGS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported service_type '{service_type}'.",
            )

    def validate_step_key(self, step_key: str) -> None:
        if step_key not in STEP_ORDER:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid step_key '{step_key}'.",
            )

    def validate_step_data(self, application: Application, step_key: str, data: dict[str, Any]) -> dict[str, Any]:
        """Validate step payload deterministically and return sanitized step data."""
        self.validate_step_key(step_key)

        lowered_keys = {k.lower().strip() for k in data.keys()}
        forbidden_found = lowered_keys & FORBIDDEN_SENSITIVE_FIELD_NAMES
        if forbidden_found:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Do not submit banking passwords, card PINs, CVVs, or OTPs.",
            )

        if step_key == "service_selection":
            selected_service = str(data.get("service_type") or application.service_type)
            self.validate_service_type(selected_service)
            cfg = SERVICE_CONFIGS[selected_service]
            cleaned = {
                "service_type": selected_service,
                "account_currency": str(data.get("account_currency") or "USD").strip()[:10],
                "initial_deposit_intent": str(data.get("initial_deposit_intent") or "").strip()[:64],
            }
            if cfg.is_loan:
                raw_amount = data.get("requested_amount")
                raw_tenure = data.get("tenure_months", 36)
                try:
                    amount = float(raw_amount)
                    tenure = int(raw_tenure)
                except (TypeError, ValueError):
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                        detail="Loan applications require numeric requested_amount and tenure_months.",
                    )
                if amount <= 0 or amount > 10_000_000:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                        detail="Requested loan amount must be between 1 and 10,000,000.",
                    )
                if tenure < 6 or tenure > 360:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                        detail="Loan tenure must be between 6 and 360 months.",
                    )
                cleaned.update(
                    {
                        "loan_type": str(data.get("loan_type") or selected_service).strip()[:64],
                        "requested_amount": amount,
                        "tenure_months": tenure,
                        "purpose": str(data.get("purpose") or "").strip()[:255],
                    }
                )
            return cleaned

        if step_key == "personal_details":
            missing_fields = [
                field for field in PERSONAL_DETAILS_REQUIRED_FIELDS if not str(data.get(field) or "").strip()
            ]
            cfg = SERVICE_CONFIGS[application.service_type]
            if cfg.is_loan and not str(data.get("annual_income_band") or "").strip():
                missing_fields.append("annual_income_band")

            if missing_fields:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Missing required personal details: {', '.join(missing_fields)}",
                )

            phone = str(data.get("phone", "")).strip()
            if len(phone) < 7 or len(phone) > 32:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Please provide a valid phone number (7-32 characters).",
                )

            allowed_fields = (
                "phone",
                "date_of_birth",
                "address_line1",
                "address_line2",
                "city",
                "state",
                "postal_code",
                "country",
                "employment_status",
                "annual_income_band",
            )
            return {k: str(data.get(k) or "").strip() for k in allowed_fields if data.get(k) is not None}

        if step_key == "documents":
            missing_docs = self.get_missing_documents(application)
            if missing_docs:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Please upload all required documents before completing this step.",
                )
            return {"acknowledged": True}

        if step_key == "review_submit":
            if not bool(data.get("consent_accepted")):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="You must confirm the onboarding declaration to complete review.",
                )
            return {"consent_accepted": True}

        return data

    def get_required_documents(self, service_type: str) -> list[str]:
        cfg = SERVICE_CONFIGS.get(service_type)
        return list(cfg.required_documents) if cfg else []

    def get_missing_documents(self, application: Application) -> list[str]:
        required = self.get_required_documents(application.service_type)
        active_doc_types = {
            doc.document_type
            for doc in application.documents
            if doc.status not in {"rejected_simulated", "needs_reupload"}
        }
        return [doc_type for doc_type in required if doc_type not in active_doc_types]

    def compute_missing_items(self, application: Application) -> list[MissingRequirementItem]:
        missing: list[MissingRequirementItem] = []
        steps_by_key = {s.step_key: s for s in application.steps}

        personal_step = steps_by_key.get("personal_details")
        if personal_step is None or personal_step.status != "completed":
            missing.append(
                MissingRequirementItem(
                    category="step",
                    key="personal_details",
                    label="Complete Personal & Contact Details",
                )
            )

        for doc_type in self.get_missing_documents(application):
            missing.append(
                MissingRequirementItem(
                    category="document",
                    key=doc_type,
                    label=DOCUMENT_LABELS.get(doc_type, doc_type),
                )
            )

        cfg = SERVICE_CONFIGS.get(application.service_type)
        if cfg and cfg.is_loan and application.loan_application is None:
            service_step = steps_by_key.get("service_selection")
            has_loan_data = bool(service_step and service_step.data_json.get("requested_amount"))
            if not has_loan_data:
                missing.append(
                    MissingRequirementItem(
                        category="field",
                        key="loan_details",
                        label="Specify requested loan amount and tenure",
                    )
                )

        return missing

    def compute_progress_percent(self, application: Application) -> int:
        steps_by_key = {s.step_key: s for s in application.steps}
        completed = 0
        for key in STEP_ORDER:
            step = steps_by_key.get(key)
            if key == "documents":
                if not self.get_missing_documents(application):
                    completed += 1
            elif step and step.status == "completed":
                completed += 1
        return int(round((completed / len(STEP_ORDER)) * 100))

    def determine_next_stage(self, application: Application) -> str:
        steps_by_key = {s.step_key: s for s in application.steps}
        for key in STEP_ORDER:
            if key == "documents":
                if self.get_missing_documents(application):
                    return "documents"
            else:
                step = steps_by_key.get(key)
                if step is None or step.status != "completed":
                    return key
        return "review_submit"
