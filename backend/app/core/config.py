"""Application settings, loaded from environment variables only (never from the repo)."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_VERSION = "2.0.0"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    # --- App ---
    app_name: str = "CareerGENAI"
    environment: Literal["local", "test", "preview", "production"] = "local"
    log_level: str = "INFO"

    # --- Database ---
    database_url: str = Field(
        default="postgresql+psycopg://careergenai:careergenai@localhost:5433/careergenai",
        description="SQLAlchemy URL. On Supabase use the transaction pooler (port 6543).",
        # POSTGRES_URL is what the Supabase ↔ Vercel integration syncs automatically.
        validation_alias=AliasChoices("DATABASE_URL", "POSTGRES_URL"),
    )

    # --- LLM ---
    ai_enabled: bool = True
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_fallback_model: str = "gemini-3.8-flash"
    gemini_thinking_level: str | None = "low"
    llm_timeout_seconds: float = 40.0
    llm_max_output_tokens: int = 8192
    analysis_deadline_seconds: float = 75.0
    # Prompt versions (files in app/prompts/). Changing them is measured by backend/evals.
    extract_prompt: str = "extract_v2"
    plan_prompt: str = "plan_v1"

    # --- Limits ---
    max_upload_bytes: int = 4 * 1024 * 1024
    max_resume_chars: int = 30_000
    min_resume_chars: int = 200
    max_job_posting_chars: int = 15_000
    rate_limit_per_hour: int = 5
    daily_budget: int = 300
    retention_days: int = 30

    # --- Security ---
    ip_hash_salt: SecretStr = SecretStr("local-dev-salt-change-me")
    cron_secret: SecretStr | None = None
    trust_proxy_headers: bool = False

    # --- Observability ---
    sentry_dsn: str | None = None

    @field_validator("database_url")
    @classmethod
    def _normalize_db_url(cls, value: str) -> str:
        # Accept the plain "postgres://" / "postgresql://" URLs that hosting providers hand out.
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                value = "postgresql+psycopg://" + value[len(prefix) :]
        if value.startswith("postgresql"):
            # Drop provider-specific query params (e.g. Supabase's "supa=") that libpq rejects.
            parts = urlsplit(value)
            allowed = {"sslmode", "connect_timeout", "application_name", "options"}
            query = urlencode([(k, v) for k, v in parse_qsl(parts.query) if k in allowed])
            value = urlunsplit(parts._replace(query=query))
        return value

    @property
    def llm_configured(self) -> bool:
        return self.ai_enabled and self.gemini_api_key is not None


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.environment == "production":
        if settings.ip_hash_salt.get_secret_value() == "local-dev-salt-change-me":
            raise RuntimeError("IP_HASH_SALT must be set in production")
        if settings.cron_secret is None:
            raise RuntimeError("CRON_SECRET must be set in production")
    return settings
