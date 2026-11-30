from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int
    document_type: str
    original_filename: str
    mime_type: str
    size_bytes: int
    status: str
    review_reason: str | None = None
    uploaded_at: datetime
    reviewed_at: datetime | None = None
    is_simulated: bool = True


class DocumentReviewRequest(BaseModel):
    status: str = Field(pattern="^(verified_simulated|rejected_simulated|needs_reupload)$")
    review_reason: str | None = Field(default=None, max_length=500)
