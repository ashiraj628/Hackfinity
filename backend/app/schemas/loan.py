from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class LoanCreateRequest(BaseModel):
    application_id: int
    loan_type: str = Field(min_length=2, max_length=64)
    requested_amount: float = Field(gt=0, le=10_000_000)
    tenure_months: int = Field(ge=6, le=360)
    purpose: str | None = Field(default=None, max_length=255)


class LoanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int
    loan_type: str
    requested_amount: float
    tenure_months: int
    purpose: str | None = None
    processing_status: str
    is_simulated: bool
    created_at: datetime
    updated_at: datetime
    simulation_notice: str = "Simulated loan processing state for hackathon demonstration."
