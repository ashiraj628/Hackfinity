from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.user import User
from app.repositories.application_repo import ApplicationRepository
from app.schemas.loan import LoanCreateRequest, LoanResponse
from app.services.application_service import ApplicationService
from app.utils.workflow_rules import SERVICE_CONFIGS


class LoanService:
    """Captures loan requests and exposes simulated processing state."""

    def __init__(self) -> None:
        self.app_repo = ApplicationRepository()
        self.app_service = ApplicationService()

    def create_or_update_loan(
        self, db: Session, user: User, payload: LoanCreateRequest
    ) -> LoanResponse:
        app = self.app_service.ensure_access(self.app_repo.get_by_id(db, payload.application_id), user)
        cfg = SERVICE_CONFIGS.get(app.service_type)
        if cfg is None or not cfg.is_loan:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Loan requests can only be attached to a loan onboarding application.",
            )
        loan = self.app_repo.upsert_loan(
            db=db,
            application_id=app.id,
            loan_type=payload.loan_type,
            requested_amount=payload.requested_amount,
            tenure_months=payload.tenure_months,
            purpose=payload.purpose,
        )
        return LoanResponse.model_validate(loan)

    def get_loan(self, db: Session, user: User, loan_id: int) -> LoanResponse:
        loan = self.app_repo.get_loan_by_id(db, loan_id)
        if loan is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Loan request not found.")
        self.app_service.ensure_access(loan.application, user)
        return LoanResponse.model_validate(loan)
