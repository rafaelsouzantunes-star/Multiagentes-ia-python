"""Configuração comum a todos os agentes (12-factor, via variáveis de ambiente)."""

from __future__ import annotations

from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_OPENAI_MODEL = "gpt-6-luna"


class BaseAgentSettings(BaseSettings):
    """Parâmetros da OpenAI e de logging compartilhados pelos três agentes.

    A chave da OpenAI é aceita como ``OPENAI_APIKEY`` ou ``OPENAI_API_KEY``.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        str_strip_whitespace=True,
    )

    openai_api_key: SecretStr = Field(
        validation_alias=AliasChoices("OPENAI_APIKEY", "OPENAI_API_KEY"),
    )
    openai_model: str = Field(default=DEFAULT_OPENAI_MODEL, min_length=1)
    openai_timeout_seconds: float = Field(default=20.0, gt=0)
    openai_max_retries: int = Field(default=2, ge=0, le=10)
    openai_temperature: float | None = Field(default=0.2, ge=0, le=2)
    openai_max_output_tokens: int = Field(default=1200, gt=0)
    log_level: str = "INFO"

    @field_validator("openai_api_key")
    @classmethod
    def _api_key_not_blank(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("OPENAI_APIKEY não pode ser vazia")
        return value

    @field_validator("openai_temperature", mode="before")
    @classmethod
    def _blank_temperature_is_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("log_level")
    @classmethod
    def _upper_log_level(cls, value: str) -> str:
        return value.upper()
