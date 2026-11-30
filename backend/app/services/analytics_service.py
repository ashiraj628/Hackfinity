from sqlalchemy.orm import Session

from app.repositories.analytics_repo import AnalyticsRepository
from app.schemas.admin import AnalyticsFunnelResponse, EventCountItem, FunnelStageCount


class AnalyticsService:
    """Computes deterministic onboarding funnel and drop-off metrics."""

    def __init__(self) -> None:
        self.analytics_repo = AnalyticsRepository()

    def get_funnel_metrics(self, db: Session) -> AnalyticsFunnelResponse:
        totals = self.analytics_repo.get_application_totals(db)
        event_counts = [
            EventCountItem(event_type=event_type, count=count)
            for event_type, count in self.analytics_repo.get_event_counts(db)
        ]

        created_count = self.analytics_repo.count_distinct_applications_with_event(
            db, "application_created"
        )
        personal_saved = self.analytics_repo.count_distinct_applications_with_event(
            db, "step_saved", step_key="personal_details"
        )
        doc_uploaded = self.analytics_repo.count_distinct_applications_with_event(
            db, "document_upload_succeeded"
        )
        submitted_count = self.analytics_repo.count_distinct_applications_with_event(
            db, "application_submitted"
        )

        raw_stages = [
            ("application_created", "Application Created", created_count),
            ("personal_details_saved", "Personal Details Saved", personal_saved),
            ("document_uploaded", "Document Uploaded", doc_uploaded),
            ("application_submitted", "Application Submitted", submitted_count),
        ]

        base_count = created_count if created_count > 0 else 1
        funnel_stages: list[FunnelStageCount] = []
        prev_count = created_count

        for idx, (stage_key, label, count) in enumerate(raw_stages):
            conversion = round((count / base_count) * 100, 1) if created_count > 0 else 0.0
            if idx == 0 or prev_count == 0:
                drop_off = 0.0
            else:
                drop_off = round(max(0.0, ((prev_count - count) / prev_count) * 100), 1)
            funnel_stages.append(
                FunnelStageCount(
                    stage=stage_key,
                    label=label,
                    count=count,
                    conversion_from_start_pct=conversion,
                    drop_off_from_previous_pct=drop_off,
                )
            )
            prev_count = count

        return AnalyticsFunnelResponse(
            total_applications=totals["total_applications"],
            submitted_applications=totals["submitted_applications"],
            approved_simulated_count=totals["approved_simulated_count"],
            rejected_simulated_count=totals["rejected_simulated_count"],
            funnel_stages=funnel_stages,
            event_counts=event_counts,
        )
