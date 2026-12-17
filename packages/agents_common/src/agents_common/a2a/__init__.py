"""Utilitários A2A (Agent Card, autenticação, mensagens, servidor de especialista)."""

from agents_common.a2a.auth import (
    A2A_RPC_PATH,
    A2A_VERSION,
    A2A_VERSION_HEADER,
    AGENT_CARD_PATH,
    API_KEY_HEADER,
    ApiKeyMiddleware,
    api_key_matches,
    api_key_scheme,
    require_api_key,
)
from agents_common.a2a.card import SkillSpec, build_agent_card, card_from_dict, card_to_dict
from agents_common.a2a.messages import (
    RESPOSTA_ESPECIALISTA,
    Confianca,
    ConsultaEspecialista,
    MotivoRejeicao,
    ResultadoEspecialista,
)
from agents_common.a2a.validation import (
    AgentCardValidationError,
    agent_card_errors,
    validate_agent_card,
)

__all__ = [
    "A2A_RPC_PATH",
    "A2A_VERSION",
    "A2A_VERSION_HEADER",
    "AGENT_CARD_PATH",
    "API_KEY_HEADER",
    "RESPOSTA_ESPECIALISTA",
    "AgentCardValidationError",
    "ApiKeyMiddleware",
    "Confianca",
    "ConsultaEspecialista",
    "MotivoRejeicao",
    "ResultadoEspecialista",
    "SkillSpec",
    "agent_card_errors",
    "api_key_matches",
    "api_key_scheme",
    "build_agent_card",
    "card_from_dict",
    "card_to_dict",
    "require_api_key",
    "validate_agent_card",
]
