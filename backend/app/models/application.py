from datetime import datetime, timezone
from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    service_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    current_stage: Mapped[str] = mapped_column(String(64), default="service_selection", nullable=False)
    status: Mapped[str] = mapped_column(String(64), default="draft", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="applications")
    steps: Mapped[list["ApplicationStep"]] = relationship(
        back_populates="application", cascade="all, delete-orphan"
    )
    documents: Mapped[list["UploadedDocument"]] = relationship(
        back_populates="application", cascade="all, delete-orphan"
    )
    kyc_review: Mapped["KYCReview | None"] = relationship(
        back_populates="application", uselist=False, cascade="all, delete-orphan"
    )
    loan_application: Mapped["LoanApplication | None"] = relationship(
        back_populates="application", uselist=False, cascade="all, delete-orphan"
    )
    events: Mapped[list["OnboardingEvent"]] = relationship(
        back_populates="application", cascade="all, delete-orphan"
    )


class ApplicationStep(Base):
    __tablename__ = "application_steps"
    __table_args__ = (UniqueConstraint("application_id", "step_key", name="uq_application_step_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    application_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    data_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    application: Mapped["Application"] = relationship(back_populates="steps")
