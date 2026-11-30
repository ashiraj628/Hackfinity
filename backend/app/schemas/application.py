from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class ApplicationCreateRequest(BaseModel):
    service_type: str = Field(
        description="One of savings_account, checking_account, personal_loan, home_loan"
    )


class StepSaveRequest(BaseModel):
    data: dict[str, Any] = Field(default_factory=dict)
    mark_viewed_only: bool = False


class ApplicationStepResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    step_key: str
    status: str
    data_json: dict[str, Any]
    completed_at: datetime | None = None
    updated_at: datetime


class DocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_type: str
    original_filename: str
    mime_type: str
    size_bytes: int
    status: str
    review_reason: str | None = None
    uploaded_at: datetime
    reviewed_at: datetime | None = None


class KYCReviewSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    reason: str | None = None
    is_simulated: bool
    reviewed_at: datetime | None = None


class LoanSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    loan_type: str
    requested_amount: float
    tenure_months: int
    purpose: str | None = None
    processing_status: str
    is_simulated: bool


class MissingRequirementItem(BaseModel):
    category: str  # "step" | "field" | "document"
    key: str
    label: str


class ApplicationSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    service_type: str
    service_label: str
    current_stage: str
    status: str
    progress_percent: int
    created_at: datetime
    updated_at: datetime


class ApplicationDetailResponse(ApplicationSummaryResponse):
    required_documents: list[str]
    missing_items: list[MissingRequirementItem]
    can_submit: bool
    steps: list[ApplicationStepResponse]
    documents: list[DocumentSummary]
    kyc_review: KYCReviewSummary | None = None
    loan_application: LoanSummary | None = None
    simulation_notice: str = (
        "Prototype Notice: KYC verification and loan processing states are simulated for demonstration."
    )


class ApplicationSubmitResponse(BaseModel):
    application: ApplicationDetailResponse
    message: str
