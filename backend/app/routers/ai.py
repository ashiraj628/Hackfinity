from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.ai import AIChatRequest, AIChatResponse
from app.services.ai_service import AIGuidanceService

router = APIRouter(prefix="/ai", tags=["AI Guidance"])
ai_service = AIGuidanceService()


@router.post("/chat", response_model=AIChatResponse)
async def ask_assistant(
    payload: AIChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AIChatResponse:
    return await ai_service.ask(db, current_user, payload)
