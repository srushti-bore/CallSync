"""Validated runtime configuration for CallSync backend services."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[3]

_INSECURE_PLACEHOLDER_SECRETS = {
    "",
    "change-me",
    "change-me-in-local-env-only",
    "replace-with-32-plus-byte-random-secret",
    "secret",
}


class Settings(BaseSettings):
    """Application settings loaded strictly from environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="CALLSYNC_",
        env_file=(
            _REPO_ROOT / "apps" / "api" / ".env",
            _REPO_ROOT / "apps" / "worker" / ".env",
            _REPO_ROOT / ".env",
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Literal["development", "test", "staging", "production"] = "development"
    app_name: str = "CallSync API"
    api_v1_prefix: str = "/api/v1"

    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/callsync"
    )
    db_pool_size: int = Field(default=5, ge=1, le=100)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    db_pool_timeout_seconds: int = Field(default=30, ge=1, le=120)

    jwt_secret: str = Field(
        default="dev-only-insecure-secret-do-not-use-in-prod-0000"
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=15, ge=1, le=60)
    refresh_token_expire_days: int = Field(default=30, ge=1, le=90)
    password_reset_token_ttl_minutes: int = Field(default=30, ge=5, le=1440)
    auth_rate_limit_max_attempts: int = Field(default=10, ge=1, le=1000)
    auth_rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600)

    cors_origins: str = "http://localhost:3000"
    log_level: str = "INFO"

    brevo_api_key: str | None = None
    brevo_sender_email: str = "no-reply@callsync.app"
    brevo_sender_name: str = "CallSync"
    brevo_base_url: str = "https://api.brevo.com/v3"
    web_app_url: str = "http://localhost:3000"

    supabase_url: str | None = None
    supabase_service_role_key: str | None = None
    supabase_storage_bucket: str = "callsync-recordings"
    storage_signed_url_ttl_seconds: int = Field(default=300, ge=30, le=3600)
    max_recording_size_bytes: int = Field(default=104_857_600, ge=1024)
    max_chunk_size_bytes: int = Field(default=10_485_760, ge=1024, le=52_428_800)
    max_recording_duration_ms: int = Field(default=7_200_000, ge=1000)
    upload_session_ttl_hours: int = Field(default=24, ge=1, le=168)
    default_retention_days: int = Field(default=90, ge=1, le=3650)

    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str | None = None
    celery_result_backend: str | None = None
    celery_task_always_eager: bool = False
    celery_max_retries: int = Field(default=5, ge=0, le=20)

    gemini_api_key: str | None = None
    gemini_transcription_model: str = "gemini-3.5-transcribe"
    gemini_analysis_model: str = "gemini-3.8-flash"
    gemini_timeout_seconds: float = Field(default=60.0, ge=5.0, le=300.0)
    gemini_inline_audio_max_bytes: int = Field(default=18_000_000, ge=1024)
    gemini_segment_duration_ms: int = Field(default=1_500_000, ge=60_000, le=1_800_000)
    gemini_segment_overlap_ms: int = Field(default=5_000, ge=0, le=30_000)
    gemini_prompt_version: str = "v1.0"

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Ensure bare PostgreSQL URIs select the installed psycopg v3 driver explicitly."""
        if value.startswith("postgres://"):
            return "postgresql+psycopg://" + value[len("postgres://") :]
        if value.startswith("postgresql://"):
            return "postgresql+psycopg://" + value[len("postgresql://") :]
        return value

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret(cls, value: str, info) -> str:
        """Reject placeholder or short JWT secrets outside local dev/test."""
        env = info.data.get("env", "development")
        if env in {"staging", "production"}:
            if value.strip().lower() in _INSECURE_PLACEHOLDER_SECRETS or len(value) < 32:
                raise ValueError(
                    "CALLSYNC_JWT_SECRET must be at least 32 characters and non-placeholder in staging/production."
                )
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins cleanly."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached validated Settings instance."""
    return Settings()
