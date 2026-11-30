from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.repositories.user_repo import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserProfileUpdate, UserResponse
from app.utils.rate_limiter import rate_limiter


class AuthService:
    """Handles registration, login, token creation, and user profile management."""

    def __init__(self) -> None:
        self.user_repo = UserRepository()

    def register(self, db: Session, payload: RegisterRequest) -> TokenResponse:
        existing = self.user_repo.get_by_email(db, payload.email)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )

        password_hash = hash_password(payload.password)
        user = self.user_repo.create_user(
            db=db,
            full_name=payload.full_name,
            email=payload.email,
            password_hash=password_hash,
            role="customer",
        )
        token = create_access_token(subject=str(user.id), role=user.role)
        return TokenResponse(access_token=token, user=UserResponse.model_validate(user))

    def login(self, db: Session, payload: LoginRequest, client_ip: str = "unknown") -> TokenResponse:
        settings = get_settings()
        rate_limiter.check(
            key=f"login:{client_ip}:{payload.email.lower()}",
            max_requests=settings.login_rate_limit_max,
            window_seconds=settings.login_rate_limit_window_seconds,
        )

        user = self.user_repo.get_by_email(db, payload.email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )

        token = create_access_token(subject=str(user.id), role=user.role)
        return TokenResponse(access_token=token, user=UserResponse.model_validate(user))

    def update_profile(self, db: Session, user: User, payload: UserProfileUpdate) -> UserResponse:
        updates = payload.model_dump(exclude_unset=True)
        full_name = updates.pop("full_name", None)
        if full_name:
            user.full_name = full_name.strip()
            db.commit()
            db.refresh(user)
        if updates:
            self.user_repo.upsert_profile(db, user, updates)
        refreshed = self.user_repo.get_by_id(db, user.id)
        return UserResponse.model_validate(refreshed)
