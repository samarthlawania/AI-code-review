from pathlib import Path
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = Field(default="AI Code Review API", min_length=1)
    app_env: Literal["development", "production"] = "development"
    api_version: str = Field(default="v1", pattern=r"^v[1-9][0-9]*$")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    cors_allowed_origins: list[AnyHttpUrl] = Field(default_factory=list)

    database_url: SecretStr = Field(min_length=1)
    redis_url: SecretStr | None = None
    celery_broker_url: SecretStr | None = None
    celery_result_backend: SecretStr | None = None

    llm_provider: Literal["openai", "gemini", "ollama"] = "openai"
    openai_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    ollama_base_url: str | None = None

    github_app_id: int | None = None
    github_private_key_path: Path | None = None
    github_webhook_secret: SecretStr | None = None

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        return value.upper()

    @field_validator("cors_allowed_origins")
    @classmethod
    def validate_origins(cls, origins: list[AnyHttpUrl]) -> list[AnyHttpUrl]:
        for origin in origins:
            if (
                origin.username or origin.password or origin.path not in (None, "/")
                or origin.query is not None or origin.fragment is not None
            ):
                raise ValueError("CORS origins must contain only scheme, host and optional port")
        return origins

    @property
    def broker_url(self) -> SecretStr:
        return self.celery_broker_url or self.redis_url or SecretStr("redis://localhost:6379/0")

    @property
    def result_backend(self) -> SecretStr:
        return self.celery_result_backend or self.redis_url or SecretStr("redis://localhost:6379/1")

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        hide_input_in_errors=True,
        extra="ignore",
    )


settings = Settings()