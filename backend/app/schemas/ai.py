from pydantic import BaseModel, Field


class AIChatRequest(BaseModel):
    application_id: int
    question: str = Field(min_length=2, max_length=1000)


class AIChatResponse(BaseModel):
    answer: str
    mode: str  # "openai" | "gemini" | "deterministic_fallback" | "guardrail_refusal"
    guardrail_triggered: bool = False
    context_summary: dict
    suggested_questions: list[str]
