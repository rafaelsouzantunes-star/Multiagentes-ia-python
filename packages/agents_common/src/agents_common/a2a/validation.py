"""Validação do Agent Card contra o perfil do projeto (contracts/agent-card.schema.json)."""

from __future__ import annotations

import json
from functools import cache
from importlib import resources
from typing import Any

import jsonschema


class AgentCardValidationError(ValueError):
    """O card não atende ao perfil exigido."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


@cache
def agent_card_schema() -> dict[str, Any]:
    text = (
        resources.files("agents_common.a2a")
        .joinpath("agent-card.schema.json")
        .read_text(encoding="utf-8")
    )
    schema: dict[str, Any] = json.loads(text)
    return schema


def agent_card_errors(card: dict[str, Any]) -> list[str]:
    """Lista de problemas do card (vazia se válido). Inclui unicidade dos ids de skill."""
    validator = jsonschema.Draft202012Validator(agent_card_schema())
    errors = [
        f"{'/'.join(str(p) for p in err.absolute_path) or '<raiz>'}: {err.message}"
        for err in validator.iter_errors(card)
    ]
    skills = card.get("skills")
    if isinstance(skills, list):
        ids = [s.get("id") for s in skills if isinstance(s, dict)]
        if len(ids) != len(set(ids)):
            errors.append("skills: ids duplicados")
    return errors


def validate_agent_card(card: dict[str, Any]) -> None:
    """Levanta ``AgentCardValidationError`` se o card for inválido."""
    errors = agent_card_errors(card)
    if errors:
        raise AgentCardValidationError(errors)
