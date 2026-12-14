"""Configuração do Especialista em Segurança da Informação."""

from __future__ import annotations

from pydantic import AliasChoices, Field, SecretStr

from agents_common.settings import BaseAgentSettings

AGENT_NAME = "security-agent"
VERSION = "1.0.0"


class SecurityAgentSettings(BaseAgentSettings):
    public_base_url: str = Field(
        default="http://security-agent:8001",
        validation_alias=AliasChoices("SECURITY_AGENT_PUBLIC_BASE_URL", "PUBLIC_BASE_URL"),
    )
    # No Docker Compose a variável é A2A_API_KEY; localmente reaproveita SECURITY_AGENT_API_KEY.
    a2a_api_key: SecretStr = Field(
        validation_alias=AliasChoices("A2A_API_KEY", "SECURITY_AGENT_API_KEY"),
    )
