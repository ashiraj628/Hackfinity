from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.application import Application
from app.models.user import User
from app.repositories.analytics_repo import AnalyticsRepository
from app.repositories.application_repo import ApplicationRepository
from app.repositories.notification_repo import NotificationRepository
from app.repositories.user_repo import UserRepository
from app.schemas.application import (
    ApplicationCreateRequest,
    ApplicationDetailResponse,
    ApplicationStepResponse,
    ApplicationSubmitResponse,
    ApplicationSummaryResponse,
    DocumentSummary,
    KYCReviewSummary,
    LoanSummary,
    StepSaveRequest,
)
from app.services.workflow_service import WorkflowService
from app.utils.workflow_rules import SERVICE_CONFIGS, STEP_ORDER


class ApplicationService:
    """Orchestrates application lifecycle, ownership checks, step persistence, and submission."""

    def __init__(self) -> None:
        self.app_repo = ApplicationRepository()
        self.user_repo = UserRepository()
        self.analytics_repo = AnalyticsRepository()
        self.notification_repo = NotificationRepository()
        self.workflow = WorkflowService()

    def ensure_access(self, application: Application | None, user: User) -> Application:
        if application is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Application not found.",
            )
        if user.role != "admin" and application.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this application.",
            )
        return application

    def to_summary(self, application: Application) -> ApplicationSummaryResponse:
        cfg = SERVICE_CONFIGS.get(application.service_type)
        return ApplicationSummaryResponse(
            id=application.id,
            user_id=application.user_id,
            service_type=application.service_type,
            service_label=cfg.label if cfg else application.service_type,
            current_stage=application.current_stage,
            status=application.status,
            progress_percent=self.workflow.compute_progress_percent(application),
            created_at=application.created_at,
            updated_at=application.updated_at,
        )

    def to_detail(self, application: Application) -> ApplicationDetailResponse:
        summary = self.to_summary(application)
        missing = self.workflow.compute_missing_items(application)
        steps_sorted = sorted(
            application.steps,
            key=lambda s: STEP_ORDER.index(s.step_key) if s.step_key in STEP_ORDER else 99,
        )
        return ApplicationDetailResponse(
            **summary.model_dump(),
            required_documents=self.workflow.get_required_documents(application.service_type),
            missing_items=missing,
            can_submit=len(missing) == 0 and application.status not in {"submitted", "approved_simulated"},
            steps=[ApplicationStepResponse.model_validate(s) for s in steps_sorted],
            documents=[DocumentSummary.model_validate(d) for d in application.documents],
            kyc_review=(
                KYCReviewSummary.model_validate(application.kyc_review)
                if application.kyc_review
                else None
            ),
            loan_application=(
                LoanSummary.model_validate(application.loan_application)
                if application.loan_application
                else None
            ),
        )

    def create_application(
        self, db: Session, user: User, payload: ApplicationCreateRequest
    ) -> ApplicationDetailResponse:
        self.workflow.validate_service_type(payload.service_type)
        app = self.app_repo.create_application(
            db=db,
            user_id=user.id,
            service_type=payload.service_type,
            step_keys=STEP_ORDER,
        )
        self.analytics_repo.log_event(
            db=db,
            application_id=app.id,
            event_type="application_created",
            step_key="service_selection",
            metadata={"service_type": payload.service_type},
        )
        return self.to_detail(app)

    def list_my_applications(self, db: Session, user: User) -> list[ApplicationSummaryResponse]:
        apps = self.app_repo.list_by_user(db, user.id)
        return [self.to_summary(a) for a in apps]

    def get_application(self, db: Session, user: User, application_id: int) -> ApplicationDetailResponse:
        app = self.ensure_access(self.app_repo.get_by_id(db, application_id), user)
        return self.to_detail(app)

    def save_step(
        self,
        db: Session,
        user: User,
        application_id: int,
        step_key: str,
        payload: StepSaveRequest,
    ) -> ApplicationDetailResponse:
        app = self.ensure_access(self.app_repo.get_by_id(db, application_id), user)
        self.workflow.validate_step_key(step_key)

        if app.status in {"submitted", "approved_simulated"} and not payload.mark_viewed_only:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Submitted or approved applications cannot be edited.",
            )

        if payload.mark_viewed_only:
            self.analytics_repo.log_event(
                db=db,
                application_id=app.id,
                event_type="step_viewed",
                step_key=step_key,
            )
            return self.to_detail(app)

        try:
            cleaned_data = self.workflow.validate_step_data(app, step_key, payload.data)
        except HTTPException as exc:
            self.analytics_repo.log_event(
                db=db,
                application_id=app.id,
                event_type="step_validation_failed",
                step_key=step_key,
                metadata={"status_code": exc.status_code},
            )
            raise

        step = self.app_repo.get_step(db, app.id, step_key)
        if step is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Step not found.")

        step.data_json = cleaned_data
        step.status = "completed"
        step.completed_at = datetime.now(timezone.utc)

        if step_key == "service_selection":
            new_service = cleaned_data.get("service_type", app.service_type)
            app.service_type = new_service
            cfg = SERVICE_CONFIGS[new_service]
            if cfg.is_loan and "requested_amount" in cleaned_data:
                self.app_repo.upsert_loan(
                    db=db,
                    application_id=app.id,
                    loan_type=cleaned_data.get("loan_type", new_service),
                    requested_amount=float(cleaned_data["requested_amount"]),
                    tenure_months=int(cleaned_data.get("tenure_months", 36)),
                    purpose=cleaned_data.get("purpose"),
                )

        if step_key == "personal_details":
            self.user_repo.upsert_profile(db, user, cleaned_data)

        db.commit()
        refreshed = self.app_repo.get_by_id(db, app.id)
        assert refreshed is not None
        refreshed.current_stage = self.workflow.determine_next_stage(refreshed)
        db.commit()
        db.refresh(refreshed)

        self.analytics_repo.log_event(
            db=db,
            application_id=app.id,
            event_type="step_saved",
            step_key=step_key,
        )
        return self.to_detail(self.app_repo.get_by_id(db, app.id))  # type: ignore[arg-type]

    def submit_application(
        self, db: Session, user: User, application_id: int
    ) -> ApplicationSubmitResponse:
        app = self.ensure_access(self.app_repo.get_by_id(db, application_id), user)
        if app.status == "submitted":
            return ApplicationSubmitResponse(
                application=self.to_detail(app),
                message="Application has already been submitted for simulated review.",
            )

        missing = self.workflow.compute_missing_items(app)
        if missing:
            missing_labels = "; ".join(item.label for item in missing)
            self.analytics_repo.log_event(
                db=db,
                application_id=app.id,
                event_type="step_validation_failed",
                step_key="review_submit",
                metadata={"missing_count": len(missing)},
            )
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Incomplete application cannot be submitted. Missing: {missing_labels}",
            )

        review_step = self.app_repo.get_step(db, app.id, "review_submit")
        if review_step is not None:
            review_step.status = "completed"
            review_step.completed_at = datetime.now(timezone.utc)
            if not review_step.data_json:
                review_step.data_json = {"consent_accepted": True}

        docs_step = self.app_repo.get_step(db, app.id, "documents")
        if docs_step is not None and docs_step.status != "completed":
            docs_step.status = "completed"
            docs_step.completed_at = datetime.now(timezone.utc)

        app.status = "submitted"
        app.current_stage = "submitted"
        kyc = self.app_repo.get_or_create_kyc_review(db, app.id)
        kyc.status = "pending_simulated_review"
        kyc.is_simulated = True

        if app.loan_application is not None:
            app.loan_application.processing_status = "simulated_underwriting_queued"

        db.commit()

        self.analytics_repo.log_event(
            db=db,
            application_id=app.id,
            event_type="application_submitted",
            step_key="review_submit",
        )
        self.notification_repo.create(
            db=db,
            user_id=app.user_id,
            application_id=app.id,
            title="Application Submitted",
            message=(
                f"Your {SERVICE_CONFIGS[app.service_type].label} application (#{app.id}) "
                "has been submitted for simulated KYC review."
            ),
        )

        refreshed = self.app_repo.get_by_id(db, app.id)
        assert refreshed is not None
        return ApplicationSubmitResponse(
            application=self.to_detail(refreshed),
            message="Application submitted successfully for simulated KYC review.",
        )
