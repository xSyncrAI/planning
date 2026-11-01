"""Validated local environment configuration."""

import math
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SYNCRAI_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="xSyncrAI API", min_length=1)
    environment: Literal["local", "test", "development", "staging", "production"] = (
        "local"
    )
    debug: bool = False

    workflow_base_url: str = "http://127.0.0.1:8001"
    workflow_timeout_seconds: float = 5.0

    @field_validator("workflow_base_url")
    @classmethod
    def valid_workflow_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or "?" in value
            or "#" in value
            or parsed.path not in ("", "/")
            or any(char.isspace() for char in value)
        ):
            raise ValueError(
                "Workflow target must be an HTTP(S) origin without credentials"
            )
        # Accessing port also rejects malformed ports.
        if parsed.port is not None and not 1 <= parsed.port <= 65535:
            raise ValueError("Invalid workflow target port")
        return value.rstrip("/")

    @field_validator("workflow_timeout_seconds")
    @classmethod
    def valid_workflow_timeout(cls, value: float) -> float:
        if not math.isfinite(value) or value <= 0:
            raise ValueError("Workflow timeout must be finite and positive")
        return value

    account_database_file: str | None = None
    account_public_origin: str = "https://localhost"
    account_trusted_origins: list[str] = ["https://localhost"]
    account_local_http: bool = False

    @model_validator(mode="after")
    def account_transport(self):
        from src.account_config import validate_transport

        validate_transport(self)
        return self
