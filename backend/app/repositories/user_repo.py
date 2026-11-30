from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.user import User, UserProfile


class UserRepository:
    """Database operations for users and user profiles."""

    def get_by_id(self, db: Session, user_id: int) -> User | None:
        stmt = select(User).options(joinedload(User.profile)).where(User.id == user_id)
        return db.scalars(stmt).first()

    def get_by_email(self, db: Session, email: str) -> User | None:
        stmt = select(User).options(joinedload(User.profile)).where(User.email == email.lower())
        return db.scalars(stmt).first()

    def create_user(
        self,
        db: Session,
        full_name: str,
        email: str,
        password_hash: str,
        role: str = "customer",
    ) -> User:
        user = User(
            full_name=full_name.strip(),
            email=email.strip().lower(),
            password_hash=password_hash,
            role=role,
        )
        db.add(user)
        db.flush()
        profile = UserProfile(user_id=user.id)
        db.add(profile)
        db.commit()
        db.refresh(user)
        return user

    def upsert_profile(self, db: Session, user: User, fields: dict) -> UserProfile:
        profile = user.profile
        if profile is None:
            profile = UserProfile(user_id=user.id)
            db.add(profile)
        for key, value in fields.items():
            if hasattr(profile, key):
                setattr(profile, key, value)
        db.commit()
        db.refresh(profile)
        return profile
