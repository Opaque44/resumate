"""Application configuration loaded from environment variables."""

import json
from functools import lru_cache
from typing import Annotated

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings backed by environment variables."""

    app_name: str = "ResuMate API"
    app_env: str = "development"
    log_level: str = "INFO"

    # Supports either a comma-separated string or a JSON array in CORS_ORIGINS.
    cors_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # PDF upload & extraction safety limits.
    max_upload_size_mb: int = Field(default=5, ge=1, le=50)
    max_pdf_pages: int = Field(default=20, ge=1, le=100)
    max_extracted_chars: int = Field(default=100_000, ge=1000, le=500_000)
    max_json_body_kb: int = Field(default=128, ge=16, le=1024)

    # Groq API configuration (SecretStr masks the key in repr/logs).
    groq_api_key: SecretStr = Field(default=SecretStr(""))
    groq_model: str = Field(default="openai/gpt-oss-120b")
    groq_timeout_seconds: float = Field(default=30.0, gt=0, le=120)
    groq_max_tokens_parse: int = Field(default=2048, ge=256, le=8192)
    groq_max_tokens_chat: int = Field(default=1024, ge=128, le=4096)
    groq_max_tokens_ats: int = Field(default=1024, ge=128, le=4096)
    groq_max_tokens_match: int = Field(default=1024, ge=128, le=4096)

    # In-memory session and chat limits.
    session_ttl_minutes: int = Field(default=30, ge=1, le=1440)
    max_sessions: int = Field(default=100, ge=1, le=10000)
    max_chat_history: int = Field(default=20, ge=2, le=200)
    max_question_chars: int = Field(default=1000, ge=50, le=5000)
    max_job_description_chars: int = Field(default=15000, ge=200, le=50000)

    @property
    def max_upload_size_bytes(self) -> int:
        """Return the upload size limit in bytes."""
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def max_json_body_bytes(self) -> int:
        """Return the JSON request body size limit in bytes."""
        return self.max_json_body_kb * 1024

    @model_validator(mode="after")
    def validate_production_cors(self) -> "Settings":
        """Disallow wildcard '*' CORS origins when running in production."""
        if self.app_env.strip().lower() == "production" and "*" in self.cors_origins:
            raise ValueError("Wildcard '*' in CORS_ORIGINS is not permitted in production.")
        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        """Parse CORS_ORIGINS from a comma-separated string, JSON list, or Python list."""
        if isinstance(value, list):
            return [str(origin).strip() for origin in value if str(origin).strip()]

        if isinstance(value, str):
            trimmed = value.strip()
            if not trimmed:
                return []
            if trimmed.startswith("["):
                parsed = json.loads(trimmed)
                if not isinstance(parsed, list):
                    raise ValueError("CORS_ORIGINS JSON value must be a list of strings.")
                return [str(origin).strip() for origin in parsed if str(origin).strip()]
            return [origin.strip() for origin in trimmed.split(",") if origin.strip()]

        raise ValueError("CORS_ORIGINS must be a comma-separated string or a list of origins.")


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so env parsing happens once per process."""
    return Settings()
