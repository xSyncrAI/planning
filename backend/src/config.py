"""Validated local environment configuration."""

import math
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.contracts.business_v3 import MatchingConfiguration
from src.contracts.business_v4 import ExtractionConfiguration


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

    large_csv_enabled: bool = False

    matching_configuration: MatchingConfiguration = MatchingConfiguration()
    extraction_configuration: ExtractionConfiguration | None = None

    @field_validator("extraction_configuration", mode="before")
    @classmethod
    def extraction_json(cls, value):
        if isinstance(value, dict):
            import json

            return ExtractionConfiguration.model_validate_json(
                json.dumps(value, allow_nan=False)
            )
        return value

    @field_validator("matching_configuration", mode="before")
    @classmethod
    def matching_json(cls, value):
        # Settings JSON is decoded to a dict before nested validation. Preserve
        # the wire model's strict scalar checks while admitting JSON UUIDs.
        if isinstance(value, dict):
            import json

            return MatchingConfiguration.model_validate_json(
                json.dumps(value, allow_nan=False)
            )
        return value

    analysis_max_cases: int = Field(default=1000, ge=1, le=1000)
    analysis_max_lines: int = Field(default=10000, ge=1, le=10000)
    analysis_max_snapshot_bytes: int = Field(
        default=16 * 1024 * 1024, ge=1024, le=16 * 1024 * 1024
    )
    analysis_max_request_bytes: int = Field(
        default=1024 * 1024, ge=1024, le=1024 * 1024
    )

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

    account_smtp_host: str | None = None
    account_smtp_port: int = Field(default=1025, ge=1, le=65535)
    account_smtp_sender: str = "no-reply@xsyncrai.test"
    account_smtp_timeout: float = Field(default=5.0, gt=0, le=30)
    account_trusted_proxies: list[str] = []

    @field_validator("account_smtp_host", "account_smtp_sender")
    @classmethod
    def safe_mail_setting(cls, value):
        if value is not None and (not value or any(c.isspace() for c in value)):
            raise ValueError("Invalid mail configuration")
        return value

    @field_validator("account_trusted_proxies")
    @classmethod
    def proxy_networks(cls, values):
        import ipaddress

        for value in values:
            network = ipaddress.ip_network(value)
            if network.prefixlen == 0:
                raise ValueError("Explicit proxy networks required")
        return values

    sync_enabled: bool = False
    sync_database_file: str | None = None
    sync_service_secret_file: str | None = None
    usage_service_secret_file: str | None = None

    validation_enabled: bool = False
    normalization_enabled: bool = False
    validation_scanner_host: str = "scanner"
    validation_scanner_port: int = Field(default=3310, ge=1, le=65535)

    intake_quarantine_root: str | None = None
    intake_storage_slots: int = Field(default=20, ge=1, le=1000)
    business_database_file: str | None = None
    account_database_file: str | None = None
    account_public_origin: str = "https://localhost"
    account_trusted_origins: list[str] = ["https://localhost"]
    account_local_http: bool = False

    @model_validator(mode="after")
    def account_transport(self):
        from src.account_config import validate_transport

        validate_transport(self)
        if self.sync_enabled and not all(
            (
                self.sync_database_file,
                self.sync_service_secret_file,
                self.intake_quarantine_root,
            )
        ):
            raise ValueError(
                "Sync requires runtime, service and private evidence capabilities"
            )
        if self.validation_enabled or self.normalization_enabled:
            import sys

            if sys.platform != "linux":
                raise ValueError(
                    "Evidence validation/normalization requires Linux/Compose"
                )
            if not self.business_database_file or not self.intake_quarantine_root:
                raise ValueError(
                    "Validation requires explicit business database and private storage"
                )
        return self
