from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.application import Application
from app.models.notification_analytics import AdminActivityLog, OnboardingEvent
from app.models.review_loan import KYCReview


class AnalyticsRepository:
    """Database operations for onboarding funnel events and admin audit logs."""

    def log_event(
        self,
        db: Session,
        application_id: int,
        event_type: str,
        step_key: str | None = None,
        metadata: dict | None = None,
    ) -> OnboardingEvent:
        event = OnboardingEvent(
            application_id=application_id,
            event_type=event_type,
            step_key=step_key,
            metadata_json=metadata or {},
        )
        db.add(event)
        db.commit()
        db.refresh(event)
        return event

    def get_event_counts(self, db: Session) -> list[tuple[str, int]]:
        stmt = (
            select(OnboardingEvent.event_type, func.count(OnboardingEvent.id))
            .group_by(OnboardingEvent.event_type)
            .order_by(func.count(OnboardingEvent.id).desc())
        )
        return [(row[0], int(row[1])) for row in db.execute(stmt).all()]

    def count_distinct_applications_with_event(
        self, db: Session, event_type: str, step_key: str | None = None
    ) -> int:
        stmt = select(func.count(func.distinct(OnboardingEvent.application_id))).where(
            OnboardingEvent.event_type == event_type
        )
        if step_key is not None:
            stmt = stmt.where(OnboardingEvent.step_key == step_key)
        result = db.scalar(stmt)
        return int(result or 0)

    def get_application_totals(self, db: Session) -> dict[str, int]:
        total = int(db.scalar(select(func.count(Application.id))) or 0)
        submitted = int(
            db.scalar(
                select(func.count(Application.id)).where(
                    Application.status.in_(
                        ["submitted", "approved_simulated", "rejected_simulated", "needs_more_info"]
                    )
                )
            )
            or 0
        )
        approved = int(
            db.scalar(
                select(func.count(KYCReview.id)).where(KYCReview.status == "approved_simulated")
            )
            or 0
        )
        rejected = int(
            db.scalar(
                select(func.count(KYCReview.id)).where(KYCReview.status == "rejected_simulated")
            )
            or 0
        )
        return {
            "total_applications": total,
            "submitted_applications": submitted,
            "approved_simulated_count": approved,
            "rejected_simulated_count": rejected,
        }

    def log_admin_action(
        self,
        db: Session,
        admin_id: int,
        action: str,
        target_type: str,
        target_id: int,
        details: dict | None = None,
    ) -> AdminActivityLog:
        entry = AdminActivityLog(
            admin_id=admin_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details_json=details or {},
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)
        return entry

    def list_admin_logs(self, db: Session, limit: int = 50) -> list[AdminActivityLog]:
        stmt = (
            select(AdminActivityLog)
            .order_by(AdminActivityLog.created_at.desc(), AdminActivityLog.id.desc())
            .limit(limit)
        )
        return list(db.scalars(stmt).all())
