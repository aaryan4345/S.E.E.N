"""Application settings loaded from environment variables (and `backend/.env` in development).

Secrets are typed as `SecretStr` so they never appear in reprs, logs or error messages.
"""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent
DEFAULT_DATA_DIR = REPO_ROOT / "data"


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class ConfigurationError(RuntimeError):
    """Raised at startup when configuration is invalid. Messages never contain secret values."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Environment = Environment.DEVELOPMENT
    log_level: str = "INFO"

    data_dir: Path = DEFAULT_DATA_DIR
    database_url: str | None = Field(
        default=None,
        description="SQLAlchemy URL. Defaults to a SQLite file inside data_dir.",
    )
    auto_migrate: bool = Field(
        default=True,
        description="Run Alembic migrations on startup. Disable when migrating separately.",
    )

    gemini_api_key: SecretStr | None = None

    session_cookie_name: str = "cu_session"
    session_cookie_secure: bool | None = Field(
        default=None, description="Defaults to True in production, False otherwise."
    )
    session_max_age_days: int = Field(default=30, ge=1, le=365)

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    max_upload_mb: int = Field(default=50, ge=1, le=500)
    data_retention_days: int = Field(default=7, ge=1, le=365)
    retention_sweep_minutes: int = Field(default=60, ge=1, le=1440)

    @model_validator(mode="after")
    def _apply_environment_rules(self) -> Settings:
        if self.session_cookie_secure is None:
            self.session_cookie_secure = self.app_env is Environment.PRODUCTION
        if self.app_env is Environment.PRODUCTION:
            problems: list[str] = []
            if not self.ai_configured:
                problems.append("GEMINI_API_KEY is required in production")
            if not self.session_cookie_secure:
                problems.append("SESSION_COOKIE_SECURE must be true in production")
            if problems:
                raise ConfigurationError("Invalid configuration: " + "; ".join(problems))
        return self

    @property
    def ai_configured(self) -> bool:
        return (
            self.gemini_api_key is not None and self.gemini_api_key.get_secret_value().strip() != ""
        )

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{self.data_dir / 'chat_universe.db'}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
