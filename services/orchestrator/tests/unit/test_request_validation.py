"""T029 — validação de entrada antes de qualquer chamada ao LLM (FR-002, SC-005)."""

from collections.abc import Callable
from typing import Any

import pytest

LONG_NOME = "a" * 101
LONG_PERGUNTA = "p" * 2001


@pytest.mark.parametrize(
    ("body", "campo"),
    [
        ({"pergunta": "Oi?"}, "nome"),
        ({"nome": "Maria"}, "pergunta"),
        ({"nome": "", "pergunta": "Oi?"}, "nome"),
        ({"nome": "   ", "pergunta": "Oi?"}, "nome"),
        ({"nome": "Maria", "pergunta": "  \n "}, "pergunta"),
        ({"nome": LONG_NOME, "pergunta": "Oi?"}, "nome"),
        ({"nome": "Maria", "pergunta": LONG_PERGUNTA}, "pergunta"),
        ({"nome": "Ma\x00ria", "pergunta": "Oi?"}, "nome"),
        ({"nome": "Maria", "pergunta": "Oi\x07?"}, "pergunta"),
        ({"nome": "Maria", "pergunta": "Oi?", "admin": True}, "admin"),
        ({"nome": 123, "pergunta": "Oi?"}, "nome"),
    ],
)
async def test_invalid_input_returns_422_without_llm(
    build_system: Callable[..., Any], body: dict[str, Any], campo: str
) -> None:
    system = await build_system(discover=False)
    r = await system.client.post("/v1/atendimentos", json=body)
    assert r.status_code == 422
    assert r.headers["content-type"].startswith("application/problem+json")
    payload = r.json()
    assert campo in {e["campo"] for e in payload["errors"]}
    assert system.router_llm.fake.call_count == 0


async def test_non_json_body_returns_422(build_system: Callable[..., Any]) -> None:
    system = await build_system(discover=False)
    r = await system.client.post(
        "/v1/atendimentos", content=b"nao e json", headers={"content-type": "application/json"}
    )
    assert r.status_code == 422
    assert system.router_llm.fake.call_count == 0


async def test_limits_are_inclusive_and_input_is_trimmed(build_system: Callable[..., Any]) -> None:
    system = await build_system(discover=False)
    r = await system.client.post(
        "/v1/atendimentos",
        json={
            "nome": "  " + "a" * 100 + " ",
            "pergunta": "Como redefino\nminha senha?" + "x" * 1974,
        },
    )
    assert r.status_code == 200
    assert r.json()["nome"] == "a" * 100
