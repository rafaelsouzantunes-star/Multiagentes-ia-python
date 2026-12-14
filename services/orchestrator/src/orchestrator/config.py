"""Configuração do Orquestrador (data-model.md, tabela "Configuração")."""

from __future__ import annotations

from pydantic import AliasChoices, Field, SecretStr, field_validator

from agents_common.settings import BaseAgentSettings

AGENT_NAME = "orchestrator"
VERSION = "1.0.0"

# Mapeia o ``name`` do Agent Card para a variável com a chave A2A correspondente.
SECURITY_AGENT = "security-agent"
COMMERCIAL_AGENT = "commercial-agent"


class OrchestratorSettings(BaseAgentSettings):
    specialist_urls: str = "http://security-agent:8001,http://commercial-agent:8002"
    security_agent_api_key: SecretStr | None = None
    commercial_agent_api_key: SecretStr | None = None
    a2a_timeout_seconds: float = Field(default=15.0, gt=0)
    a2a_max_retries: int = Field(default=2, ge=0, le=10)
    agent_card_refresh_seconds: float = Field(default=60.0, gt=0)
    request_deadline_seconds: float = Field(default=30.0, gt=0)
    orchestrator_api_key: SecretStr | None = None
    public_base_url: str = Field(
        default="http://orchestrator:8000",
        validation_alias=AliasChoices("ORCHESTRATOR_PUBLIC_BASE_URL", "PUBLIC_BASE_URL"),
    )

    @field_validator(
        "security_agent_api_key", "commercial_agent_api_key", "orchestrator_api_key", mode="before"
    )
    @classmethod
    def _blank_is_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def specialist_url_list(self) -> list[str]:
        return [u.strip().rstrip("/") for u in self.specialist_urls.split(",") if u.strip()]

    def api_key_for(self, agent_name: str) -> str | None:
        secret = {
            SECURITY_AGENT: self.security_agent_api_key,
            COMMERCIAL_AGENT: self.commercial_agent_api_key,
        }.get(agent_name)
        return secret.get_secret_value() if secret else None

    @property
    def orchestrator_key(self) -> str | None:
        return self.orchestrator_api_key.get_secret_value() if self.orchestrator_api_key else None
