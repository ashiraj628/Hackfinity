from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.security import hash_password
from app.database.base import Base
from app.database.connection import get_db
from app.main import create_app
from app.repositories.user_repo import UserRepository
from app.utils.rate_limiter import rate_limiter


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "test_bankease.db"
    storage_path = tmp_path / "storage"
    storage_path.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_path))
    monkeypatch.setenv("MAX_UPLOAD_SIZE_BYTES", "10240")
    monkeypatch.setenv("AI_PROVIDER", "fallback")
    monkeypatch.setenv("SEED_DEMO_ADMIN", "false")
    get_settings.cache_clear()
    rate_limiter.reset()

    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)
    Base.metadata.create_all(bind=engine)

    # Seed an admin user for admin RBAC tests
    with TestingSessionLocal() as db:
        UserRepository().create_user(
            db=db,
            full_name="Test Admin",
            email="admin@bankease.com",
            password_hash=hash_password("AdminPass123!"),
            role="admin",
        )

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    get_settings.cache_clear()
