from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.database.connection import get_db
from app.models.user import User
from app.schemas.admin import (
    AdminApplicationQueueItem,
    AdminAuditLogResponse,
    AnalyticsFunnelResponse,
    KYCReviewDecisionRequest,
    KYCReviewResponse,
)
from app.schemas.application import ApplicationDetailResponse
from app.schemas.document import DocumentResponse, DocumentReviewRequest
from app.services.admin_service import AdminService
from app.services.analytics_service import AnalyticsService
from app.services.application_service import ApplicationService

router = APIRouter(prefix="/admin", tags=["Admin"])
admin_service = AdminService()
analytics_service = AnalyticsService()
app_service = ApplicationService()


@router.get("/analytics/funnel", response_model=AnalyticsFunnelResponse)
def get_analytics_funnel(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AnalyticsFunnelResponse:
    return analytics_service.get_funnel_metrics(db)


@router.get("/applications", response_model=list[AdminApplicationQueueItem])
def list_admin_applications(
    status: str | None = Query(default=None),
    service_type: str | None = Query(default=None),
    search: str | None = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[AdminApplicationQueueItem]:
    return admin_service.list_application_queue(
        db, status_filter=status, service_type=service_type, search=search
    )


@router.get("/applications/{application_id}", response_model=ApplicationDetailResponse)
def get_admin_application_detail(
    application_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApplicationDetailResponse:
    return app_service.get_application(db, admin, application_id)


@router.patch("/documents/{document_id}/review", response_model=DocumentResponse)
def review_document(
    document_id: int,
    payload: DocumentReviewRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    return admin_service.review_document(db, admin, document_id, payload)


@router.patch("/applications/{application_id}/kyc", response_model=KYCReviewResponse)
def review_kyc(
    application_id: int,
    payload: KYCReviewDecisionRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> KYCReviewResponse:
    return admin_service.review_kyc(db, admin, application_id, payload)


@router.get("/audit-logs", response_model=list[AdminAuditLogResponse])
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[AdminAuditLogResponse]:
    return admin_service.list_audit_logs(db, limit=limit)
