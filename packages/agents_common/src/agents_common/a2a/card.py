"""Construtor de Agent Card (A2A v1.0) a partir de configuração e lista de skills."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentProvider,
    AgentSkill,
    APIKeySecurityScheme,
    SecurityRequirement,
    SecurityScheme,
)
from a2a.types.a2a_pb2 import StringList
from google.protobuf.json_format import MessageToDict, ParseDict

from agents_common.a2a.auth import A2A_RPC_PATH, A2A_VERSION, API_KEY_HEADER

DEFAULT_ORGANIZATION = "Empresa de TI (exemplo)"


@dataclass(frozen=True)
class SkillSpec:
    """Skill anunciada no Agent Card (data-model.md: Skill)."""

    id: str
    name: str
    description: str
    tags: list[str] = field(default_factory=list)
    examples: list[str] = field(default_factory=list)


def build_agent_card(
    *,
    name: str,
    description: str,
    version: str,
    base_url: str,
    skills: list[SkillSpec],
    organization: str = DEFAULT_ORGANIZATION,
) -> AgentCard:
    """Card com interface JSON-RPC 1.0, sem streaming/push e autenticação por API key."""
    return AgentCard(
        name=name,
        description=description,
        version=version,
        provider=AgentProvider(organization=organization, url=base_url.rstrip("/")),
        supported_interfaces=[
            AgentInterface(
                protocol_binding="JSONRPC",
                url=base_url.rstrip("/") + A2A_RPC_PATH,
                protocol_version=A2A_VERSION,
            )
        ],
        capabilities=AgentCapabilities(streaming=False, push_notifications=False),
        default_input_modes=["text/plain", "application/json"],
        default_output_modes=["application/json", "text/plain"],
        skills=[
            AgentSkill(
                id=s.id,
                name=s.name,
                description=s.description,
                tags=s.tags,
                examples=s.examples,
            )
            for s in skills
        ],
        security_schemes={
            "apiKey": SecurityScheme(
                api_key_security_scheme=APIKeySecurityScheme(
                    location="header",
                    name=API_KEY_HEADER,
                )
            )
        },
        security_requirements=[SecurityRequirement(schemes={"apiKey": StringList()})],
    )


def card_to_dict(card: AgentCard) -> dict[str, Any]:
    """Serialização JSON do card (mesma do endpoint ``/.well-known/agent-card.json``)."""
    result: dict[str, Any] = MessageToDict(card)
    return result


def card_from_dict(data: dict[str, Any]) -> AgentCard:
    """Converte o JSON do card para o tipo do SDK (campos desconhecidos são ignorados)."""
    card = AgentCard()
    ParseDict(data, card, ignore_unknown_fields=True)
    return card
