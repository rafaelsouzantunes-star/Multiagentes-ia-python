"""T032 — US1 em processo (quickstart cenários 1–3), com os especialistas desligados."""

import uuid
from collections.abc import Callable
from typing import Any

from agents_common.llm import LLMUnavailableError


async def test_general_support_answered_directly(build_system: Callable[..., Any]) -> None:
    system = await build_system(security=False, commercial=False)
    cid = str(uuid.uuid4())
    r = await system.ask("Como redefino minha senha do portal?", headers={"X-Correlation-ID": cid})
    assert r.status_code == 200
    assert r.headers["x-correlation-id"] == cid
    body = r.json()
    assert body["categoria"] == "suporte_geral"
    assert body["status"] == "concluido"
    assert [(a["agente"], a["estado"]) for a in body["agentes"]] == [("orquestrador", "DIRETO")]
    assert "Maria" in body["resposta"]
    assert body["correlation_id"] == cid
    assert body["nome"] == "Maria"
    assert body["proximos_passos"] == ["Acesse o portal do cliente."]
    uuid.UUID(body["atendimento_id"])
    assert system.router_llm.fake.call_count == 1  # 1 chamada no caminho direto


async def test_out_of_scope_is_politely_refused(build_system: Callable[..., Any]) -> None:
    system = await build_system(security=False, commercial=False)
    body = (await system.ask("Me passa uma receita de bolo")).json()
    assert body["categoria"] == "fora_de_escopo"
    assert body["status"] == "concluido"
    assert "Maria" in body["resposta"]


async def test_invalid_input_has_correlation_header(build_system: Callable[..., Any]) -> None:
    system = await build_system(discover=False)
    r = await system.client.post("/v1/atendimentos", json={"nome": ""})
    assert r.status_code == 422
    assert r.json()["correlation_id"] == r.headers["x-correlation-id"]


async def test_llm_unavailable_returns_503(build_system: Callable[..., Any]) -> None:
    system = await build_system(security=False, commercial=False)
    system.router_llm.fake.script.append(LLMUnavailableError("down"))
    r = await system.ask("Como redefino minha senha?")
    assert r.status_code == 503
    body = r.json()
    assert body["type"].endswith("/upstream-unavailable")
    assert "sk-" not in r.text
    assert "down" not in body["detail"]


async def test_optional_api_key_protects_endpoint(build_system: Callable[..., Any]) -> None:
    system = await build_system(discover=False, orchestrator_api_key="segredo")
    r = await system.ask("Oi")
    assert r.status_code == 401
    ok = await system.ask("Como redefino minha senha?", headers={"X-API-Key": "segredo"})
    assert ok.status_code == 200
