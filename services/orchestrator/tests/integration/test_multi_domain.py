"""T075 — pergunta de múltiplos domínios (quickstart cenário 8)."""

import asyncio
import time
from collections.abc import Callable
from typing import Any

from agents_common.llm import FakeLLMClient, LLMOutputError

PERGUNTA = "O plano Enterprise inclui certificação ISO 27001?"


def _estados(body: dict[str, Any]) -> dict[str, str]:
    return {a["agente"]: a["estado"] for a in body["agentes"]}


async def test_both_specialists_are_consulted_and_consolidated(
    build_system: Callable[..., Any],
) -> None:
    system = await build_system()
    body = (await system.ask(PERGUNTA, nome="Carlos")).json()
    assert body["categoria"] == "multipla"
    assert body["status"] == "concluido"
    assert _estados(body) == {
        "orquestrador": "DIRETO",
        "security-agent": "COMPLETED",
        "commercial-agent": "COMPLETED",
    }
    assert "Resposta consolidada" in body["resposta"]
    assert "Carlos" in body["resposta"]
    # roteamento + consolidação
    assert system.router_llm.fake.call_count == 2


async def test_one_specialist_down_gives_partial(build_system: Callable[..., Any]) -> None:
    system = await build_system(commercial=False)
    body = (await system.ask(PERGUNTA)).json()
    assert body["status"] == "parcial"
    assert _estados(body)["security-agent"] == "COMPLETED"
    assert _estados(body)["commercial-agent"] == "INDISPONIVEL"
    assert "comercial" in body["resposta"]  # avisa que a parte comercial ficou sem resposta


async def test_both_down_gives_failure(build_system: Callable[..., Any]) -> None:
    system = await build_system(security=False, commercial=False)
    body = (await system.ask(PERGUNTA)).json()
    assert body["status"] == "falha"


async def test_consolidation_failure_falls_back_to_concatenation(
    build_system: Callable[..., Any], factories: Any
) -> None:
    router = factories.router_llm(consolidation=LLMOutputError("x"))
    system = await build_system(router_llm=router)
    body = (await system.ask(PERGUNTA)).json()
    assert body["status"] == "concluido"
    assert "criptografados" in body["resposta"]
    assert "ERP Nexus" in body["resposta"]


async def test_delegation_runs_in_parallel(
    build_system: Callable[..., Any], factories: Any
) -> None:
    def slow(answer: Callable[[str], dict[str, Any]]) -> FakeLLMClient:
        llm: FakeLLMClient = factories.specialist_llm(answer)
        llm.latency = 0.4
        return llm

    system = await build_system(
        security=factories.security_app(slow(factories.specialist_answer)),
        commercial=factories.commercial_app(slow(factories.commercial_answer)),
    )
    started = time.monotonic()
    body = (await system.ask(PERGUNTA)).json()
    elapsed = time.monotonic() - started
    assert body["status"] == "concluido"
    assert elapsed < 0.75, elapsed  # sequencial levaria >= 0.8 s
    await asyncio.sleep(0)
