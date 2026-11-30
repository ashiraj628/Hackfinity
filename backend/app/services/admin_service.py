from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.user import User
from app.repositories.analytics_repo import AnalyticsRepository
from app.repositories.application_repo import ApplicationRepository
from app.repositories.notification_repo import NotificationRepository
from app.schemas.admin import (
    AdminApplicationQueueItem,
    AdminAuditLogResponse,
    KYCReviewDecisionRequest,
    KYCReviewResponse,
)
from app.schemas.document import DocumentResponse, DocumentReviewRequest
from app.utils.workflow_rules import SERVICE_CONFIGS


class AdminService:
    """Admin operations for application queue review, document decisions, and audit logging."""

    def __init__(self) -> None:
        self.app_repo = ApplicationRepository()
        self.analytics_repo = AnalyticsRepository()
        self.notification_repo = NotificationRepository()

    def list_application_queue(
        self,
        db: Session,
        status_filter: str | None = None,
        service_type: str | None = None,
        search: str | None = None,
    ) -> list[AdminApplicationQueueItem]:
        apps = self.app_repo.list_all(db, status=status_filter, service_type=service_type)
        items: list[AdminApplicationQueueItem] = []
        search_lower = search.strip().lower() if search else None

        for app in apps:
            applicant_name = app.user.full_name if app.user else "Unknown"
            applicant_email = app.user.email if app.user else ""
            if search_lower and (
                search_lower not in applicant_name.lower()
                and search_lower not in applicant_email.lower()
                and search_lower not in str(app.id)
            ):
                continue

            cfg = SERVICE_CONFIGS.get(app.service_type)
            pending_docs = sum(
                1 for d in app.documents if d.status == "pending_simulated_review"
            )
            items.append(
                AdminApplicationQueueItem(
                    id=app.id,
                    user_id=app.user_id,
                    applicant_name=applicant_name,
                    applicant_email=applicant_email,
                    service_type=app.service_type,
                    service_label=cfg.label if cfg else app.service_type,
                    current_stage=app.current_stage,
                    status=app.status,
                    kyc_status=app.kyc_review.status if app.kyc_review else None,
                    documents_count=len(app.documents),
                    pending_documents_count=pending_docs,
                    created_at=app.created_at,
                    updated_at=app.updated_at,
                )
            )
        return items

    def review_document(
        self,
        db: Session,
        admin: User,
        document_id: int,
        payload: DocumentReviewRequest,
    ) -> DocumentResponse:
        doc = self.app_repo.get_document_by_id(db, document_id)
        if doc is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

        doc.status = payload.status
        doc.review_reason = payload.review_reason
        doc.reviewed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(doc)

        self.analytics_repo.log_admin_action(
            db=db,
            admin_id=admin.id,
            action=f"document_review:{payload.status}",
            target_type="uploaded_document",
            target_id=doc.id,
            details={
                "application_id": doc.application_id,
                "document_type": doc.document_type,
                "status": payload.status,
                "has_reason": bool(payload.review_reason),
            },
        )

        self.notification_repo.create(
            db=db,
            user_id=doc.application.user_id,
            application_id=doc.application_id,
            title="Document Review Update (Simulated)",
            message=(
                f"Your {doc.document_type.replace('_', ' ')} for application #{doc.application_id} "
                f"was marked '{payload.status}'."
                + (f" Note: {payload.review_reason}" if payload.review_reason else "")
            ),
        )
        return DocumentResponse.model_validate(doc)

    def review_kyc(
        self,
        db: Session,
        admin: User,
        application_id: int,
        payload: KYCReviewDecisionRequest,
    ) -> KYCReviewResponse:
        app = self.app_repo.get_by_id(db, application_id)
        if app is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Application not found."
            )
        if app.status == "in_progress":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot complete KYC review before the customer submits the application.",
            )

        review = self.app_repo.get_or_create_kyc_review(db, app.id)
        review.status = payload.status
        review.reviewer_id = admin.id
        review.reason = payload.reason
        review.is_simulated = True
        review.reviewed_at = datetime.now(timezone.utc)

        app.status = payload.status
        if app.loan_application is not None:
            if payload.status == "approved_simulated":
                app.loan_application.processing_status = "simulated_pre_approved"
            elif payload.status == "rejected_simulated":
                app.loan_application.processing_status = "simulated_declined"
            else:
                app.loan_application.processing_status = "simulated_additional_info_requested"

        db.commit()
        db.refresh(review)

        self.analytics_repo.log_admin_action(
            db=db,
            admin_id=admin.id,
            action=f"kyc_review:{payload.status}",
            target_type="application",
            target_id=app.id,
            details={"status": payload.status, "has_reason": bool(payload.reason)},
        )

        self.notification_repo.create(
            db=db,
            user_id=app.user_id,
            application_id=app.id,
            title="Application KYC Review Update (Simulated)",
            message=(
                f"Simulated KYC review for application #{app.id} is now '{payload.status}'."
                + (f" Reason: {payload.reason}" if payload.reason else "")
            ),
        )
        return KYCReviewResponse.model_validate(review)

    def list_audit_logs(self, db: Session, limit: int = 50) -> list[AdminAuditLogResponse]:
        logs = self.analytics_repo.list_admin_logs(db, limit=limit)
        return [AdminAuditLogResponse.model_validate(entry) for entry in logs]
