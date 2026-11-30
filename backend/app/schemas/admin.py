from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class FunnelStageCount(BaseModel):
    stage: str
    label: str
    count: int
    conversion_from_start_pct: float
    drop_off_from_previous_pct: float


class EventCountItem(BaseModel):
    event_type: str
    count: int


class AnalyticsFunnelResponse(BaseModel):
    total_applications: int
    submitted_applications: int
    approved_simulated_count: int
    rejected_simulated_count: int
    funnel_stages: list[FunnelStageCount]
    event_counts: list[EventCountItem]


class AdminApplicationQueueItem(BaseModel):
    id: int
    user_id: int
    applicant_name: str
    applicant_email: str
    service_type: str
    service_label: str
    current_stage: str
    status: str
    kyc_status: str | None = None
    documents_count: int
    pending_documents_count: int
    created_at: datetime
    updated_at: datetime


class KYCReviewDecisionRequest(BaseModel):
    status: str = Field(
        pattern="^(approved_simulated|rejected_simulated|needs_more_info)$"
    )
    reason: str | None = Field(default=None, max_length=500)


class KYCReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int
    status: str
    reviewer_id: int | None = None
    reason: str | None = None
    is_simulated: bool
    reviewed_at: datetime | None = None


class AdminAuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    admin_id: int
    action: str
    target_type: str
    target_id: int
    details_json: dict[str, Any]
    created_at: datetime
