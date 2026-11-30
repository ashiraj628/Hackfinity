from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "BankEase"
    app_env: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api"

    # Defaults to SQLite for zero-config local demo; override with PostgreSQL URL in .env / Docker
    database_url: str = "sqlite:///./bankease_demo.db"

    jwt_secret_key: str = "dev-insecure-secret-key-change-in-production-32bytes"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    storage_dir: str = "./storage"
    max_upload_size_bytes: int = 5 * 1024 * 1024  # 5 MB

    login_rate_limit_max: int = 10
    login_rate_limit_window_seconds: int = 60
    ai_rate_limit_max: int = 20
    ai_rate_limit_window_seconds: int = 60

    ai_provider: str = "fallback"  # openai | gemini | fallback
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    seed_demo_admin: bool = False
    demo_admin_email: str = "admin@bankease.com"
    demo_admin_password: str = "ChangeMeAdmin123!"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_storage_dir(self) -> Path:
        path = Path(self.storage_dir)
        if not path.is_absolute():
            backend_root = Path(__file__).resolve().parents[2]
            path = backend_root / path
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
