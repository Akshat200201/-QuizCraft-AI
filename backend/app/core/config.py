"""Application settings loaded from environment variables.

All environment-specific values (secrets, limits, provider model names, origins)
live here so business logic never reads ``os.environ`` directly.
"""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

AppEnv = Literal["development", "test", "production"]

_PLACEHOLDER_SECRETS = {"", "replace_me", "change_me", "changeme"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "QuizCraft AI API"
    app_env: AppEnv = "development"
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"
    log_json: bool = True

    # --- Database ---------------------------------------------------------
    database_url: str = Field(
        # 127.0.0.1 (not "localhost"): avoids a slow IPv6 fallback on Windows.
        default="postgresql+asyncpg://quizcraft:quizcraft@127.0.0.1:5432/quizcraft",
        description="SQLAlchemy async URL (postgresql+asyncpg://...)",
    )
    db_pool_size: int = Field(default=5, ge=1)
    db_max_overflow: int = Field(default=10, ge=0)
    db_connect_timeout_seconds: float = Field(default=5.0, gt=0)

    # --- Auth ---------------------------------------------------------------
    jwt_secret_key: SecretStr = SecretStr("replace_me")
    access_token_expire_minutes: int = Field(default=30, ge=1, le=24 * 60)
    refresh_token_expire_days: int = Field(default=14, ge=1, le=90)
    # None = secure cookies automatically in production only.
    cookie_secure: bool | None = None

    # --- Rate limits (in-memory; per API instance) --------------------------
    rate_limit_enabled: bool = True
    login_rate_limit_per_minute: int = Field(default=10, ge=1)
    register_rate_limit_per_hour: int = Field(default=20, ge=1)
    generation_rate_limit_per_hour: int = Field(default=30, ge=1)
    upload_rate_limit_per_hour: int = Field(default=30, ge=1)

    # --- AI provider --------------------------------------------------------
    # "stub" produces deterministic placeholder questions for local dev / E2E tests
    # without an API key. It is refused in production.
    ai_provider: Literal["gemini", "stub"] = "gemini"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.8-flash"
    gemini_temperature: float = Field(default=0.6, ge=0, le=2)
    gemini_timeout_seconds: float = Field(default=90, gt=0, le=600)
    gemini_max_retries: int = Field(default=2, ge=0, le=5)
    gemini_retry_base_delay_seconds: float = Field(default=1.5, ge=0)
    gemini_max_output_tokens: int = Field(default=16384, ge=1024)

    # --- Generation ---------------------------------------------------------
    quiz_min_questions: int = Field(default=5, ge=1)
    quiz_max_questions: int = Field(default=30, ge=1, le=100)
    generation_job_timeout_seconds: float = Field(default=240, gt=0)
    generation_max_concurrency: int = Field(default=4, ge=1)
    generation_max_active_jobs_per_user: int = Field(default=2, ge=1)

    # --- Documents ----------------------------------------------------------
    max_upload_size_mb: int = Field(default=20, ge=1, le=100)
    max_pdf_pages: int = Field(default=300, ge=1)
    max_extracted_chars: int = Field(default=500_000, ge=1000)
    max_source_chars_per_prompt: int = Field(default=60_000, ge=2000)
    document_processing_timeout_seconds: float = Field(default=120, gt=0)
    storage_backend: Literal["local"] = "local"
    local_storage_path: str = "./storage"

    # --- HTTP ---------------------------------------------------------------
    allowed_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )
    metrics_enabled: bool = True
    # If set, /metrics requires 'Authorization: Bearer <token>'.
    # Leave unset only when /metrics is reachable from a private network alone.
    metrics_token: str | None = None

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("database_url")
    @classmethod
    def _require_async_driver(cls, value: str) -> str:
        if not value.startswith("postgresql+asyncpg://"):
            raise ValueError("DATABASE_URL must use the postgresql+asyncpg:// driver")
        return value

    @model_validator(mode="after")
    def _validate_cross_field(self) -> "Settings":
        if self.quiz_min_questions > self.quiz_max_questions:
            raise ValueError("QUIZ_MIN_QUESTIONS must be <= QUIZ_MAX_QUESTIONS")
        if self.app_env == "production":
            secret = self.jwt_secret_key.get_secret_value()
            if secret in _PLACEHOLDER_SECRETS:
                raise ValueError("JWT_SECRET_KEY must be set to a real secret in production")
            if len(secret) < 32:
                raise ValueError("JWT_SECRET_KEY must be at least 32 characters in production")
            if self.ai_provider == "stub":
                raise ValueError("AI_PROVIDER=stub is not allowed in production")
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def docs_enabled(self) -> bool:
        """OpenAPI docs are only published outside production (BRD §12)."""
        return not self.is_production

    @property
    def secure_cookies(self) -> bool:
        return self.is_production if self.cookie_secure is None else self.cookie_secure

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
