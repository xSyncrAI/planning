"""Only explicit explanation OpenAI mode reads local .env settings."""

from pathlib import Path
from typing import Annotated

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class ExplanationSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=None, extra="ignore", hide_input_in_errors=True
    )
    api_key: SecretStr = Field(validation_alias="OPENAI_API_KEY")
    model: Annotated[str, Field(min_length=1, max_length=256)] = Field(
        validation_alias="SYNCRAI_EXPLANATION_MODEL"
    )
    input_tokens: Annotated[int, Field(ge=1000, le=12000)] = Field(
        default=12000, validation_alias="SYNCRAI_EXPLANATION_INPUT_TOKENS"
    )
    output_tokens: Annotated[int, Field(ge=1000, le=8192)] = Field(
        default=8192, validation_alias="SYNCRAI_EXPLANATION_OUTPUT_TOKENS"
    )

    @classmethod
    def load(cls):
        return cls(_env_file=ROOT / ".env", _env_file_encoding="utf-8")
