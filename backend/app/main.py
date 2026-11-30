from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.security import hash_password
from app.database.base import Base
from app.database.connection import SessionLocal, engine
from app.models import *  # noqa: F401, F403
from app.repositories.user_repo import UserRepository
from app.routers import admin, ai, applications, auth, documents, loans, notifications


def _seed_optional_admin() -> None:
    settings = get_settings()
    if not settings.seed_demo_admin:
        return
    db = SessionLocal()
    try:
        repo = UserRepository()
        existing = repo.get_by_email(db, settings.demo_admin_email)
        if existing is None:
            repo.create_user(
                db=db,
                full_name="BankEase Staff Reviewer",
                email=settings.demo_admin_email,
                password_hash=hash_password(settings.demo_admin_password),
                role="admin",
            )
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.resolved_storage_dir.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    _seed_optional_admin()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="BankEase AI-assisted customer onboarding prototype API.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    api_prefix = settings.api_v1_prefix
    app.include_router(auth.router, prefix=api_prefix)
    app.include_router(applications.router, prefix=api_prefix)
    app.include_router(documents.router, prefix=api_prefix)
    app.include_router(ai.router, prefix=api_prefix)
    app.include_router(loans.router, prefix=api_prefix)
    app.include_router(notifications.router, prefix=api_prefix)
    app.include_router(admin.router, prefix=api_prefix)

    @app.get("/health", tags=["Health"])
    def health_check() -> dict[str, str]:
        return {"status": "ok", "service": settings.app_name}

    return app


app = create_app()
