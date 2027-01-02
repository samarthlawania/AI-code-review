from functools import cached_property
from pathlib import Path
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = Field(default="Code Review Platform API", min_length=1)
    app_env: Literal["development", "production", "test"] = "development"
    api_version: str = Field(default="v1", pattern=r"^v[1-9][0-9]*$")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    cors_allowed_origins: list[AnyHttpUrl] = Field(default_factory=list)

    database_url: SecretStr = Field(min_length=1)

    github_api_url: str = "https://api.github.com"
    github_app_id: int | None = None
    github_private_key: SecretStr | None = None
    github_private_key_path: Path | None = None
    github_webhook_secret: SecretStr | None = None
    github_token: SecretStr | None = None
    github_timeout_seconds: float = Field(default=15.0, gt=0)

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
    def api_prefix(self) -> str:
        return f"/api/{self.api_version}"

    @cached_property
    def github_app_private_key(self) -> str | None:
        if self.github_private_key is not None:
            return self.github_private_key.get_secret_value().replace("\\n", "\n")
        if self.github_private_key_path is not None:
            return self.github_private_key_path.read_text(encoding="utf-8")
        return None

    @property
    def github_app_configured(self) -> bool:
        return self.github_app_id is not None and (
            self.github_private_key is not None
            or self.github_private_key_path is not None
        )

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        hide_input_in_errors=True,
        extra="ignore",
    )


settings = Settings()
