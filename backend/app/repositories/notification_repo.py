from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.notification_analytics import Notification


class NotificationRepository:
    """Database operations for in-app notifications."""

    def create(
        self,
        db: Session,
        user_id: int,
        title: str,
        message: str,
        application_id: int | None = None,
    ) -> Notification:
        notification = Notification(
            user_id=user_id,
            application_id=application_id,
            title=title,
            message=message,
            is_read=False,
        )
        db.add(notification)
        db.commit()
        db.refresh(notification)
        return notification

    def list_by_user(self, db: Session, user_id: int) -> list[Notification]:
        stmt = (
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
        )
        return list(db.scalars(stmt).all())

    def get_by_id(self, db: Session, notification_id: int) -> Notification | None:
        return db.get(Notification, notification_id)
