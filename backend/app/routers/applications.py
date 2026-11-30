from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.application import (
    ApplicationCreateRequest,
    ApplicationDetailResponse,
    ApplicationSubmitResponse,
    ApplicationSummaryResponse,
    StepSaveRequest,
)
from app.services.application_service import ApplicationService

router = APIRouter(prefix="/applications", tags=["Applications"])
app_service = ApplicationService()


@router.post("", response_model=ApplicationDetailResponse, status_code=status.HTTP_201_CREATED)
def create_application(
    payload: ApplicationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApplicationDetailResponse:
    return app_service.create_application(db, current_user, payload)


@router.get("/me", response_model=list[ApplicationSummaryResponse])
def list_my_applications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ApplicationSummaryResponse]:
    return app_service.list_my_applications(db, current_user)


@router.get("/{application_id}", response_model=ApplicationDetailResponse)
def get_application(
    application_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApplicationDetailResponse:
    return app_service.get_application(db, current_user, application_id)


@router.patch("/{application_id}/steps/{step_key}", response_model=ApplicationDetailResponse)
def save_step(
    application_id: int,
    step_key: str,
    payload: StepSaveRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApplicationDetailResponse:
    return app_service.save_step(db, current_user, application_id, step_key, payload)


@router.post("/{application_id}/submit", response_model=ApplicationSubmitResponse)
def submit_application(
    application_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApplicationSubmitResponse:
    return app_service.submit_application(db, current_user, application_id)
