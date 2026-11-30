from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.user import User
from app.repositories.notification_repo import NotificationRepository
from app.schemas.notification import NotificationResponse


class NotificationService:
    """Handles customer in-app notification retrieval and read status."""

    def __init__(self) -> None:
        self.repo = NotificationRepository()

    def list_my_notifications(self, db: Session, user: User) -> list[NotificationResponse]:
        items = self.repo.list_by_user(db, user.id)
        return [NotificationResponse.model_validate(item) for item in items]

    def mark_read(self, db: Session, user: User, notification_id: int) -> NotificationResponse:
        item = self.repo.get_by_id(db, notification_id)
        if item is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
        if item.user_id != user.id and user.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to update this notification.",
            )
        item.is_read = True
        db.commit()
        db.refresh(item)
        return NotificationResponse.model_validate(item)
