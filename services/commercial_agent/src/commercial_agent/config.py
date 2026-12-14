"""Configuração do Especialista Comercial."""

from __future__ import annotations

from pydantic import AliasChoices, Field, SecretStr

from agents_common.settings import BaseAgentSettings

AGENT_NAME = "commercial-agent"
VERSION = "1.0.0"


class CommercialAgentSettings(BaseAgentSettings):
    public_base_url: str = Field(
        default="http://commercial-agent:8002",
        validation_alias=AliasChoices("COMMERCIAL_AGENT_PUBLIC_BASE_URL", "PUBLIC_BASE_URL"),
    )
    a2a_api_key: SecretStr = Field(
        validation_alias=AliasChoices("A2A_API_KEY", "COMMERCIAL_AGENT_API_KEY"),
    )
    catalog_path: str = "/app/data/catalogo.yaml"
