"""T059 — cliente A2A do Orquestrador (mensagem, retentativas, timeout e mapeamento §6)."""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest

from agents_common.a2a import A2A_VERSION, A2A_VERSION_HEADER, ConsultaEspecialista, card_to_dict
from orchestrator.a2a.client import A2ASpecialistGateway
from orchestrator.a2a.registry import SpecialistRegistry
from orchestrator.domain.enums import EstadoTarefa
from security_agent.a2a.card import build_card

SEC = "http://security-agent:8001"
AGENTE = "security-agent"
RESULTADO = {
    "no_dominio": True,
    "resposta": "Sim, os dados são criptografados.",
    "proximos_passos": ["Leia a política."],
    "confianca": "alta",
}

Reply = Callable[[dict[str, Any]], httpx.Response]


def task_reply(
    state: str = "TASK_STATE_COMPLETED",
    data: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
    artifact_name: str = "resposta-especialista",
) -> Reply:
    def reply(rpc: dict[str, Any]) -> httpx.Response:
        task: dict[str, Any] = {
            "id": "t-1",
            "contextId": "c-1",
            "status": {"state": state},
            "metadata": metadata
            or {"skill_id": "protecao-dados", "llm_tokens": {"input": 7, "output": 3}},
        }
        if data is not None:
            task["artifacts"] = [
                {"artifactId": "a-1", "name": artifact_name, "parts": [{"data": data}]}
            ]
        return httpx.Response(
            200, json={"jsonrpc": "2.0", "id": rpc["id"], "result": {"task": task}}
        )

    return reply


def status_reply(code: int) -> Reply:
    return lambda rpc: httpx.Response(code, json={"title": "erro"})


@dataclass
class FakeSpecialist:
    replies: list[Reply]
    delay: float = 0.0
    requests: list[httpx.Request] = field(default_factory=list)
    cancels: int = 0

    async def handle(self, request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, json=card_to_dict(build_card(SEC)))
        rpc = json.loads(request.content)
        if rpc["method"] == "CancelTask":
            self.cancels += 1
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": rpc["id"], "result": {}})
        self.requests.append(request)
        if self.delay:
            await asyncio.sleep(self.delay)
        reply = self.replies[min(len(self.requests), len(self.replies)) - 1]
        return reply(rpc)


async def make_gateway(
    specialist: FakeSpecialist, *, timeout_seconds: float = 2.0, retries: int = 2
) -> tuple[A2ASpecialistGateway, SpecialistRegistry, httpx.AsyncClient]:
    http = httpx.AsyncClient(
        transport=httpx.MockTransport(specialist.handle),
        headers={A2A_VERSION_HEADER: A2A_VERSION},
    )
    registry = SpecialistRegistry([SEC], http)
    await registry.discover_all()
    gateway = A2ASpecialistGateway(
        registry,
        http,
        api_key_for=lambda name: "sec-key" if name == AGENTE else None,
        timeout_seconds=timeout_seconds,
        max_retries=retries,
        backoff_initial=0.01,
    )
    return gateway, registry, http


CONSULTA = ConsultaEspecialista(pergunta="Os dados são criptografados?", nome_usuario="João")


async def _delegate(gateway: A2ASpecialistGateway, cid: str = "", deadline: float = 5.0) -> Any:
    return await gateway.delegate(
        AGENTE,
        CONSULTA,
        correlation_id=cid or str(uuid.uuid4()),
        deadline=time.monotonic() + deadline,
    )


async def test_message_carries_headers_parts_and_metadata() -> None:
    specialist = FakeSpecialist([task_reply(data=RESULTADO)])
    gateway, _, http = await make_gateway(specialist)
    cid = str(uuid.uuid4())
    result = await _delegate(gateway, cid)
    await http.aclose()

    request = specialist.requests[0]
    assert request.headers["X-API-Key"] == "sec-key"
    assert request.headers["A2A-Version"] == "1.0"
    assert request.headers["X-Correlation-ID"] == cid
    message = json.loads(request.content)["params"]["message"]
    assert message["role"] == "ROLE_USER"
    assert message["parts"][0]["text"] == CONSULTA.pergunta
    assert message["parts"][1]["data"]["nome_usuario"] == "João"
    assert message["metadata"]["correlation_id"] == cid

    assert result.estado == EstadoTarefa.COMPLETED
    assert result.resultado is not None
    assert result.agente.skill_id == "protecao-dados"
    assert result.agente.task_id == "t-1"


@pytest.mark.parametrize(
    ("state", "metadata", "esperado", "motivo"),
    [
        (
            "TASK_STATE_REJECTED",
            {"motivo_rejeicao": "pedido_recusado"},
            "REJECTED",
            "pedido_recusado",
        ),
        (
            "TASK_STATE_REJECTED",
            {"motivo_rejeicao": "fora_do_dominio"},
            "REJECTED",
            "fora_do_dominio",
        ),
        ("TASK_STATE_FAILED", {}, "FAILED", None),
        ("TASK_STATE_CANCELED", {}, "CANCELED", None),
    ],
)
async def test_state_mapping(
    state: str, metadata: dict[str, Any], esperado: str, motivo: str | None
) -> None:
    data = RESULTADO if state == "TASK_STATE_REJECTED" else None
    specialist = FakeSpecialist([task_reply(state, data=data, metadata=metadata or {"x": 1})])
    gateway, _, http = await make_gateway(specialist)
    result = await _delegate(gateway)
    await http.aclose()
    assert result.estado == EstadoTarefa(esperado)
    assert (result.motivo_rejeicao.value if result.motivo_rejeicao else None) == motivo


async def test_non_terminal_state_is_canceled_best_effort() -> None:
    specialist = FakeSpecialist([task_reply("TASK_STATE_WORKING")])
    gateway, _, http = await make_gateway(specialist)
    result = await _delegate(gateway)
    await http.aclose()
    assert result.estado == EstadoTarefa.CANCELED
    assert specialist.cancels == 1


async def test_invalid_or_missing_artifact_is_failed() -> None:
    for reply in (task_reply(data={"no_dominio": "talvez"}), task_reply(data=None)):
        gateway, _, http = await make_gateway(FakeSpecialist([reply]))
        result = await _delegate(gateway)
        await http.aclose()
        assert result.estado == EstadoTarefa.FAILED
        assert result.resultado is None


async def test_transient_error_is_retried_then_succeeds() -> None:
    specialist = FakeSpecialist([status_reply(503), task_reply(data=RESULTADO)])
    gateway, _, http = await make_gateway(specialist)
    result = await _delegate(gateway)
    await http.aclose()
    assert result.estado == EstadoTarefa.COMPLETED
    assert len(specialist.requests) == 2


async def test_exhausted_retries_mark_specialist_unavailable() -> None:
    specialist = FakeSpecialist([status_reply(502)])
    gateway, registry, http = await make_gateway(specialist, retries=2)
    result = await _delegate(gateway)
    await http.aclose()
    assert result.estado == EstadoTarefa.INDISPONIVEL
    assert len(specialist.requests) == 3  # 1 + 2 retentativas
    assert registry.get_available(AGENTE) is None


async def test_401_is_not_retried_and_maps_to_failed() -> None:
    specialist = FakeSpecialist([status_reply(401)])
    gateway, registry, http = await make_gateway(specialist)
    result = await _delegate(gateway)
    await http.aclose()
    assert result.estado == EstadoTarefa.FAILED
    assert len(specialist.requests) == 1
    assert registry.get_available(AGENTE) is not None


async def test_definitive_http_error_is_not_retried() -> None:
    specialist = FakeSpecialist([status_reply(400)])
    gateway, _, http = await make_gateway(specialist)
    result = await _delegate(gateway)
    await http.aclose()
    assert result.estado == EstadoTarefa.FAILED
    assert len(specialist.requests) == 1


async def test_timeout_respects_deadline() -> None:
    specialist = FakeSpecialist([task_reply(data=RESULTADO)], delay=5.0)
    gateway, _, http = await make_gateway(specialist, timeout_seconds=0.2, retries=1)
    started = time.monotonic()
    result = await _delegate(gateway, deadline=1.0)
    await http.aclose()
    assert time.monotonic() - started < 2.5
    assert result.estado in (EstadoTarefa.INDISPONIVEL, EstadoTarefa.CANCELED)


async def test_unknown_specialist_is_unavailable_without_calls() -> None:
    specialist = FakeSpecialist([task_reply(data=RESULTADO)])
    gateway, _, http = await make_gateway(specialist)
    result = await gateway.delegate(
        "inexistente", CONSULTA, correlation_id="x", deadline=time.monotonic() + 1
    )
    await http.aclose()
    assert result.estado == EstadoTarefa.INDISPONIVEL
    assert not specialist.requests
