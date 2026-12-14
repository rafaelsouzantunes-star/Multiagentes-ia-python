"""T097 — acurácia do roteamento com a OpenAI real (SC-002: >= 90% em 60 perguntas).

Executar com ``uv run pytest -m live``. Usa só o Router (uma chamada por pergunta).
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from agents_common.llm.openai_client import OpenAIClient
from agents_common.settings import BaseAgentSettings
from commercial_agent.a2a.card import build_card as commercial_card
from orchestrator.domain.routing import EspecialistaResumo, Router, SkillResumo
from security_agent.a2a.card import build_card as security_card

DATASET = Path("tests/datasets/roteamento.yaml")
MIN_ACCURACY = 0.90


def _dataset() -> list[dict[str, Any]]:
    data: list[dict[str, Any]] = yaml.safe_load(DATASET.read_text(encoding="utf-8"))["perguntas"]
    return data


def test_dataset_is_balanced() -> None:
    perguntas = _dataset()
    assert len(perguntas) == 60
    for categoria in ("suporte_geral", "seguranca_informacao", "comercial"):
        assert sum(p["esperado"] == categoria for p in perguntas) == 20


def _especialistas() -> list[EspecialistaResumo]:
    """Resumo das skills reais dos Agent Cards (o mesmo que o registro entrega ao roteador)."""
    return [
        EspecialistaResumo(
            nome=card.name,
            descricao=card.description,
            skills=[
                SkillResumo(s.id, s.name, s.description, list(s.examples)) for s in card.skills
            ],
        )
        for card in (security_card("http://s"), commercial_card("http://c"))
    ]


def _hit(item: dict[str, Any], categoria: str, especialistas: list[str]) -> bool:
    if categoria == item["esperado"]:
        return True
    return categoria == "multipla" and item.get("especialista") in especialistas


@pytest.mark.live
async def test_live_routing_accuracy() -> None:
    try:
        settings = BaseAgentSettings()
    except ValidationError:
        pytest.skip("OPENAI_APIKEY não configurada (.env)")
    llm = OpenAIClient(settings)
    router = Router(llm)
    especialistas = _especialistas()
    semaphore = asyncio.Semaphore(8)

    async def classify(item: dict[str, Any]) -> tuple[dict[str, Any], str, list[str]]:
        async with semaphore:
            result = await router.decide(item["pergunta"], "Cliente", especialistas)
        return item, result.decision.categoria.value, result.decision.especialistas

    try:
        results = await asyncio.gather(*(classify(i) for i in _dataset()))
    finally:
        await llm.aclose()

    erros = [(i["id"], i["esperado"], c) for i, c, e in results if not _hit(i, c, e)]
    accuracy = 1 - len(erros) / len(results)
    print(f"\nAcurácia do roteamento: {accuracy:.1%} ({len(results) - len(erros)}/{len(results)})")
    for erro in erros:
        print("  erro:", erro)
    assert accuracy >= MIN_ACCURACY, erros
