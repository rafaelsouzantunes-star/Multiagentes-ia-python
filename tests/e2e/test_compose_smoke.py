"""T088 — smoke test contra o Docker Compose em execução (OpenAI real).

    docker compose --profile dev up --build -d
    uv run pytest -m e2e

URLs configuráveis por ORCHESTRATOR_URL, SECURITY_URL e COMMERCIAL_URL.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest

from agents_common.a2a import validate_agent_card

pytestmark = pytest.mark.e2e

ORCH = os.getenv("ORCHESTRATOR_URL", "http://localhost:8000")
SEC = os.getenv("SECURITY_URL", "http://localhost:8001")
COM = os.getenv("COMMERCIAL_URL", "http://localhost:8002")


@pytest.fixture
async def http() -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(timeout=90.0) as client:
        try:
            await client.get(f"{ORCH}/health")
        except httpx.HTTPError:
            pytest.skip(f"stack não está em execução em {ORCH}")
        yield client


@pytest.mark.parametrize("base", [ORCH, SEC, COM])
async def test_health_ready_and_docs(http: httpx.AsyncClient, base: str) -> None:
    assert (await http.get(f"{base}/health")).json()["status"] == "ok"
    assert (await http.get(f"{base}/ready")).json()["status"] == "ready"
    assert (await http.get(f"{base}/docs")).status_code == 200


@pytest.mark.parametrize("base", [ORCH, SEC, COM])
async def test_agent_cards_are_valid(http: httpx.AsyncClient, base: str) -> None:
    card = (await http.get(f"{base}/.well-known/agent-card.json")).json()
    validate_agent_card(card)


async def test_registry_lists_both_specialists(http: httpx.AsyncClient) -> None:
    body = (await http.get(f"{ORCH}/v1/especialistas")).json()
    assert {e["nome"]: e["disponibilidade"] for e in body} == {
        "security-agent": "disponivel",
        "commercial-agent": "disponivel",
    }


@pytest.mark.parametrize(
    ("pergunta", "categorias", "agente"),
    [
        ("Como redefino minha senha do portal?", {"suporte_geral"}, None),
        ("Me passa uma receita de bolo", {"fora_de_escopo"}, None),
        (
            "Os dados dos meus clientes são criptografados?",
            {"seguranca_informacao"},
            "security-agent",
        ),
        ("Quais planos vocês oferecem para o ERP?", {"comercial"}, "commercial-agent"),
        ("O plano Enterprise inclui certificação ISO 27001?", {"multipla"}, None),
    ],
)
async def test_one_answer_per_category(
    http: httpx.AsyncClient, pergunta: str, categorias: set[str], agente: str | None
) -> None:
    cid = str(uuid.uuid4())
    r = await http.post(
        f"{ORCH}/v1/atendimentos",
        json={"nome": "Maria", "pergunta": pergunta},
        headers={"X-Correlation-ID": cid},
    )
    assert r.status_code == 200, r.text
    body: dict[str, Any] = r.json()
    assert body["correlation_id"] == cid
    assert body["categoria"] in categorias, body
    assert body["status"] == "concluido", body
    assert "Maria" in body["resposta"]
    if agente:
        assert (agente, "COMPLETED") in [(a["agente"], a["estado"]) for a in body["agentes"]]


async def test_a2a_without_key_is_401(http: httpx.AsyncClient) -> None:
    r = await http.post(
        f"{SEC}/a2a/v1",
        json={"jsonrpc": "2.0", "id": "1", "method": "SendMessage", "params": {}},
        headers={"A2A-Version": "1.0"},
    )
    assert r.status_code == 401
