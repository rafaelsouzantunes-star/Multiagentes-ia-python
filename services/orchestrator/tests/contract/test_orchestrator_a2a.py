"""T087 — Agent Card e endpoint A2A do Orquestrador."""

import json
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from a2a.types import TaskState

from agents_common.a2a import validate_agent_card
from agents_common.a2a.testing import artifact_data, send_message

BASE_URL = "http://orchestrator:8000"
REFERENCE = Path("specs/001-multiagent-support-a2a/contracts/orchestrator.agent-card.json")
REFERENCE_CARD = json.loads(REFERENCE.read_text(encoding="utf-8"))


async def test_orchestrator_card_is_valid(build_system: Callable[..., Any]) -> None:
    system = await build_system()
    r = await system.client.get("/.well-known/agent-card.json")
    assert r.status_code == 200
    card = r.json()
    validate_agent_card(card)
    reference = REFERENCE_CARD
    assert card["name"] == reference["name"] == "orchestrator"
    assert [s["id"] for s in card["skills"]] == [s["id"] for s in reference["skills"]]
    assert card["supportedInterfaces"][0]["url"] == f"{BASE_URL}/a2a/v1"


async def test_send_message_returns_structured_response(build_system: Callable[..., Any]) -> None:
    system = await build_system()
    cid = str(uuid.uuid4())
    task = await send_message(
        system.app,
        BASE_URL,
        text="Os dados dos meus clientes são criptografados?",
        data={"nome": "João", "pergunta": "Os dados dos meus clientes são criptografados?"},
        correlation_id=cid,
    )
    assert task.status.state == TaskState.TASK_STATE_COMPLETED
    data = artifact_data(task, "resposta-estruturada")
    assert len(data) == 1
    resposta = data[0]
    assert resposta["categoria"] == "seguranca_informacao"
    assert resposta["correlation_id"] == cid
    assert resposta["nome"] == "João"
    assert {a["agente"] for a in resposta["agentes"]} == {"orquestrador", "security-agent"}


async def test_text_only_and_invalid_input(build_system: Callable[..., Any]) -> None:
    system = await build_system()
    task = await send_message(system.app, BASE_URL, text="Como redefino minha senha do portal?")
    assert task.status.state == TaskState.TASK_STATE_COMPLETED
    assert artifact_data(task, "resposta-estruturada")[0]["categoria"] == "suporte_geral"

    invalid = await send_message(
        system.app, BASE_URL, text="x", data={"nome": "", "pergunta": "Oi?"}
    )
    assert invalid.status.state == TaskState.TASK_STATE_REJECTED


async def test_a2a_endpoint_requires_key_when_configured(
    build_system: Callable[..., Any],
) -> None:
    system = await build_system(orchestrator_api_key="orq-key")
    rpc = {
        "jsonrpc": "2.0",
        "id": "1",
        "method": "SendMessage",
        "params": {"message": {"messageId": "m1", "role": "ROLE_USER", "parts": [{"text": "Oi"}]}},
    }
    r = await system.client.post("/a2a/v1", json=rpc, headers={"A2A-Version": "1.0"})
    assert r.status_code == 401
    task = await send_message(system.app, BASE_URL, text="Oi, tudo bem?", api_key="orq-key")
    assert task.status.state == TaskState.TASK_STATE_COMPLETED
