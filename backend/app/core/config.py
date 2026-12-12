"""Application settings loaded from environment variables (and `backend/.env` in development).

Secrets are typed as `SecretStr` so they never appear in reprs, logs or error messages.
"""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent
DEFAULT_DATA_DIR = REPO_ROOT / "data"


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class GeminiTier(StrEnum):
    FREE = "free"
    PAID = "paid"


class ModelPrice(BaseModel):
    input_per_million: float = Field(ge=0)
    output_per_million: float = Field(ge=0)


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
    gemini_tier: GeminiTier = Field(
        default=GeminiTier.FREE,
        description="Billing tier of the key. On the free tier Google may use content to improve "
        "its products, and calls cost nothing (cost estimates are recorded as 0).",
    )
    # Model IDs were confirmed against the live models.list + a test call on 2026-12-12
    # (free tier: Pro models have no quota; 2.5 models are closed to new keys).
    gemini_api_version: str = "v1beta"
    gemini_text_model: str = "gemini-3.5-flash"
    gemini_fast_model: str = "gemini-3.5-flash-lite"
    gemini_image_model: str = "gemini-3.1-flash-image"
    gemini_embed_model: str = "gemini-embedding-001"
    gemini_pricing_json: dict[str, ModelPrice] = Field(
        default_factory=dict,
        description="Paid-tier USD prices per 1M tokens by model ID. Without an entry the cost "
        "estimate is left empty rather than guessed.",
    )
    intelligence_chunk_tokens: int = Field(
        default=100_000,
        ge=2_000,
        description="Estimated chat tokens per stage-1 request; longer chats are split into parts.",
    )
    intelligence_overlap_messages: int = Field(default=40, ge=0, le=500)
    ai_request_timeout_s: float = Field(default=180.0, gt=0, le=900)
    ai_max_attempts: int = Field(default=4, ge=1, le=8)
    # Background AI jobs that may run at once (jobs that depend on each other still take turns).
    job_concurrency: int = Field(default=3, ge=1, le=8)
    ai_max_retry_wait_s: float = Field(
        default=90.0,
        ge=1,
        description="Longest server-suggested wait we honour; longer ones fail as quota exhausted.",
    )

    session_cookie_name: str = "cu_session"
    session_cookie_secure: bool | None = Field(
        default=None, description="Defaults to True in production, False otherwise."
    )
    session_max_age_days: int = Field(default=30, ge=1, le=365)

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    max_upload_mb: int = Field(default=50, ge=1, le=500)
    data_retention_days: int = Field(default=7, ge=1, le=365)
    retention_sweep_minutes: int = Field(default=60, ge=1, le=1440)

    # Abuse/cost controls (in-memory, per process). See app/core/rate_limit.py.
    rate_limit_enabled: bool = True
    rate_limit_uploads_per_hour: int = Field(default=20, ge=1, le=10_000)
    rate_limit_ai_per_hour: int = Field(default=60, ge=1, le=10_000)
    rate_limit_requests_per_minute: int = Field(default=600, ge=10, le=100_000)
    rate_limit_ip_multiplier: int = Field(
        default=5, ge=1, le=100, description="Per-IP limit = per-session limit x this (shared NAT)."
    )
    trusted_proxy_hops: int = Field(
        default=0,
        ge=0,
        le=5,
        description=(
            "How many proxies you run in front of the app that append the client IP to "
            "X-Forwarded-For. 0 ignores the header (it is client-controlled otherwise)."
        ),
    )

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
