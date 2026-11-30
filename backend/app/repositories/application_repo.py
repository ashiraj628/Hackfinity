from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.application import Application, ApplicationStep
from app.models.document import UploadedDocument
from app.models.review_loan import KYCReview, LoanApplication


class ApplicationRepository:
    """Database operations for onboarding applications, steps, documents, KYC, and loans."""

    def get_by_id(self, db: Session, application_id: int) -> Application | None:
        stmt = (
            select(Application)
            .options(
                selectinload(Application.steps),
                selectinload(Application.documents),
                selectinload(Application.kyc_review),
                selectinload(Application.loan_application),
                selectinload(Application.user),
            )
            .where(Application.id == application_id)
        )
        return db.scalars(stmt).first()

    def list_by_user(self, db: Session, user_id: int) -> list[Application]:
        stmt = (
            select(Application)
            .options(
                selectinload(Application.steps),
                selectinload(Application.documents),
                selectinload(Application.kyc_review),
                selectinload(Application.loan_application),
            )
            .where(Application.user_id == user_id)
            .order_by(Application.updated_at.desc(), Application.id.desc())
        )
        return list(db.scalars(stmt).all())

    def list_all(
        self,
        db: Session,
        status: str | None = None,
        service_type: str | None = None,
    ) -> list[Application]:
        stmt = (
            select(Application)
            .options(
                selectinload(Application.user),
                selectinload(Application.steps),
                selectinload(Application.documents),
                selectinload(Application.kyc_review),
                selectinload(Application.loan_application),
            )
            .order_by(Application.updated_at.desc(), Application.id.desc())
        )
        if status:
            stmt = stmt.where(Application.status == status)
        if service_type:
            stmt = stmt.where(Application.service_type == service_type)
        return list(db.scalars(stmt).all())

    def create_application(
        self,
        db: Session,
        user_id: int,
        service_type: str,
        step_keys: tuple[str, ...],
    ) -> Application:
        app = Application(
            user_id=user_id,
            service_type=service_type,
            current_stage="personal_details",
            status="in_progress",
        )
        db.add(app)
        db.flush()

        now = datetime.now(timezone.utc)
        for key in step_keys:
            is_first = key == "service_selection"
            step = ApplicationStep(
                application_id=app.id,
                step_key=key,
                status="completed" if is_first else "pending",
                data_json={"service_type": service_type} if is_first else {},
                completed_at=now if is_first else None,
            )
            db.add(step)

        db.commit()
        return self.get_by_id(db, app.id)  # type: ignore[return-value]

    def get_step(self, db: Session, application_id: int, step_key: str) -> ApplicationStep | None:
        stmt = select(ApplicationStep).where(
            ApplicationStep.application_id == application_id,
            ApplicationStep.step_key == step_key,
        )
        return db.scalars(stmt).first()

    def get_document_by_id(self, db: Session, document_id: int) -> UploadedDocument | None:
        stmt = (
            select(UploadedDocument)
            .options(selectinload(UploadedDocument.application))
            .where(UploadedDocument.id == document_id)
        )
        return db.scalars(stmt).first()

    def add_document(
        self,
        db: Session,
        application_id: int,
        document_type: str,
        original_filename: str,
        storage_key: str,
        mime_type: str,
        size_bytes: int,
    ) -> UploadedDocument:
        doc = UploadedDocument(
            application_id=application_id,
            document_type=document_type,
            original_filename=original_filename,
            storage_key=storage_key,
            mime_type=mime_type,
            size_bytes=size_bytes,
            status="pending_simulated_review",
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        return doc

    def get_or_create_kyc_review(self, db: Session, application_id: int) -> KYCReview:
        stmt = select(KYCReview).where(KYCReview.application_id == application_id)
        review = db.scalars(stmt).first()
        if review is None:
            review = KYCReview(
                application_id=application_id,
                status="pending_simulated_review",
                is_simulated=True,
            )
            db.add(review)
            db.flush()
        return review

    def upsert_loan(
        self,
        db: Session,
        application_id: int,
        loan_type: str,
        requested_amount: float,
        tenure_months: int,
        purpose: str | None,
    ) -> LoanApplication:
        stmt = select(LoanApplication).where(LoanApplication.application_id == application_id)
        loan = db.scalars(stmt).first()
        if loan is None:
            loan = LoanApplication(
                application_id=application_id,
                loan_type=loan_type,
                requested_amount=requested_amount,
                tenure_months=tenure_months,
                purpose=purpose,
                processing_status="simulated_initial_assessment",
                is_simulated=True,
            )
            db.add(loan)
        else:
            loan.loan_type = loan_type
            loan.requested_amount = requested_amount
            loan.tenure_months = tenure_months
            loan.purpose = purpose
        db.commit()
        db.refresh(loan)
        return loan

    def get_loan_by_id(self, db: Session, loan_id: int) -> LoanApplication | None:
        stmt = (
            select(LoanApplication)
            .options(selectinload(LoanApplication.application))
            .where(LoanApplication.id == loan_id)
        )
        return db.scalars(stmt).first()
