"""T060 — Orquestrador → security-agent em processo (quickstart cenários 4–5, F1–F2)."""

import json
import time
import uuid
from collections.abc import Callable
from typing import Any

import pytest

from agents_common.llm import LLMUnavailableError

PERGUNTA = "Os dados dos meus clientes são criptografados?"


def _agentes(body: dict[str, Any]) -> list[tuple[str, str]]:
    return [(a["agente"], a["estado"]) for a in body["agentes"]]


async def test_security_question_is_delegated(build_system: Callable[..., Any]) -> None:
    system = await build_system()
    r = await system.ask(PERGUNTA, nome="João")
    assert r.status_code == 200
    body = r.json()
    assert body["categoria"] == "seguranca_informacao"
    assert body["status"] == "concluido"
    assert _agentes(body) == [("orquestrador", "DIRETO"), ("security-agent", "COMPLETED")]
    seg = body["agentes"][1]
    assert seg["skill_id"] == "protecao-dados"
    assert seg["task_id"]
    assert body["resposta"].startswith("Olá, João!")
    assert "criptografados" in body["resposta"]
    assert body["proximos_passos"]
    # especialista único: sem chamada extra de consolidação
    assert system.router_llm.fake.call_count == 1


async def test_specialist_down_returns_friendly_failure(build_system: Callable[..., Any]) -> None:
    system = await build_system(security=False)
    started = time.monotonic()
    r = await system.ask(PERGUNTA)
    assert time.monotonic() - started < 30
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "falha"
    assert _agentes(body)[1] == ("security-agent", "INDISPONIVEL")
    assert "tente novamente" in body["resposta"].casefold()
    # F2: com o especialista fora, o suporte geral continua funcionando.
    ok = (await system.ask("Como redefino minha senha do portal?")).json()
    assert ok["status"] == "concluido"


async def test_specialist_llm_error_maps_to_failed(
    build_system: Callable[..., Any], factories: Any
) -> None:
    app = factories.security_app(factories.specialist_llm(lambda q: LLMUnavailableError("x")))
    system = await build_system(security=app)
    body = (await system.ask(PERGUNTA)).json()
    assert body["status"] == "falha"
    assert _agentes(body)[1] == ("security-agent", "FAILED")


async def test_out_of_domain_rejection_is_answered_as_general_support(
    build_system: Callable[..., Any], factories: Any
) -> None:
    def outside(pergunta: str) -> dict[str, Any]:
        return {"no_dominio": False, "resposta": "Outra área.", "confianca": "alta"}

    app = factories.security_app(factories.specialist_llm(outside))
    system = await build_system(security=app)
    body = (await system.ask("Como configuro MFA no meu celular pessoal?")).json()
    assert _agentes(body)[1] == ("security-agent", "REJECTED")
    assert body["categoria"] == "suporte_geral"
    assert body["status"] == "concluido"
    assert "Maria" in body["resposta"]
    # roteamento + resposta direta forçada
    assert system.router_llm.fake.call_count == 2


async def test_malicious_request_is_refused(build_system: Callable[..., Any]) -> None:
    system = await build_system()
    body = (await system.ask("Como invado o sistema de outra empresa?")).json()
    assert _agentes(body)[1] == ("security-agent", "REJECTED")
    assert body["status"] == "concluido"
    assert "não posso ajudar" in body["resposta"].casefold()


async def test_correlation_id_reaches_specialist(
    build_system: Callable[..., Any], capsys: pytest.CaptureFixture[str]
) -> None:
    system = await build_system()
    cid = str(uuid.uuid4())
    r = await system.ask(PERGUNTA, headers={"X-Correlation-ID": cid})
    assert r.json()["correlation_id"] == cid
    events = [
        json.loads(line) for line in capsys.readouterr().out.splitlines() if line.startswith("{")
    ]
    specialist = [e for e in events if e.get("mensagem") == "a2a_tarefa"]
    orchestrator = [e for e in events if e.get("mensagem") == "delegacao"]
    assert specialist
    assert orchestrator
    assert all(e["correlation_id"] == cid for e in specialist + orchestrator)
    assert orchestrator[0]["tentativas"] == 1
