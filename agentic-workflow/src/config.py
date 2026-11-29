"""Validated local environment configuration."""

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SYNCRAI_WORKFLOW_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="xSyncrAI Workflow API", min_length=1)
    environment: Literal["local", "test", "development", "staging", "production"] = (
        "local"
    )
    debug: bool = False

    durable_enabled: bool = False
    business_enabled: bool = False
    csv_enabled: bool = False
    extraction_enabled: bool = False
    extraction_key_file: str | None = Field(default=None, repr=False)
    extraction_allowed_models: list[str] = []
    matching_enabled: bool = False
    matching_key_file: str | None = Field(default=None, repr=False)
    matching_allowed_models: list[str] = []
    database_file: str | None = Field(default=None, repr=False)
    service_secret_file: str | None = Field(default=None, repr=False)
