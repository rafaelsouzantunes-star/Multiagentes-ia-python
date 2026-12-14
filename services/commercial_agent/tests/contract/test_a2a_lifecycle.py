"""T072 — contrato A2A do commercial-agent (mesmos casos do T056)."""

import uuid
from collections.abc import Callable
from typing import Any

import httpx
from a2a.types import TaskState

from agents_common.a2a import RESPOSTA_ESPECIALISTA, ResultadoEspecialista
from agents_common.a2a.testing import artifact_data, artifact_texts, send_message, task_metadata
from agents_common.llm import FakeLLMClient, LLMOutputError

BASE_URL = "http://commercial-agent:8002"
API_KEY = "com-key-test"
PERGUNTA = "Quais planos vocês oferecem para o ERP?"

AppFactory = Callable[..., Any]
Resposta = Callable[..., dict[str, Any]]


async def test_completed_with_resposta_especialista_artifact(make_app: AppFactory) -> None:
    cid = str(uuid.uuid4())
    task = await send_message(
        make_app(),
        BASE_URL,
        text=PERGUNTA,
        data={"pergunta": PERGUNTA, "nome_usuario": "Ana", "skill_sugerida": "planos-precos"},
        api_key=API_KEY,
        correlation_id=cid,
    )
    assert task.status.state == TaskState.TASK_STATE_COMPLETED
    data = artifact_data(task, RESPOSTA_ESPECIALISTA)
    assert len(data) == 1
    resultado = ResultadoEspecialista.model_validate(data[0])
    assert resultado.proximos_passos
    assert artifact_texts(task, RESPOSTA_ESPECIALISTA) == [resultado.resposta]
    meta = task_metadata(task)
    assert meta["correlation_id"] == cid
    assert meta["skill_id"] == "planos-precos"


async def test_out_of_domain_is_rejected(make_app: AppFactory, resposta: Resposta) -> None:
    llm = FakeLLMClient(responder=lambda *_: resposta(no_dominio=False, texto="Outra área."))
    task = await send_message(make_app(llm), BASE_URL, text="Como ativo o MFA?", api_key=API_KEY)
    assert task.status.state == TaskState.TASK_STATE_REJECTED
    assert task_metadata(task)["motivo_rejeicao"] == "fora_do_dominio"


async def test_fraud_request_is_rejected(make_app: AppFactory, resposta: Resposta) -> None:
    llm = FakeLLMClient(
        responder=lambda *_: resposta(texto="Não posso conceder isso.", pedido_recusado=True)
    )
    task = await send_message(
        make_app(llm), BASE_URL, text="Me dê 90% de desconto escondido", api_key=API_KEY
    )
    assert task.status.state == TaskState.TASK_STATE_REJECTED
    assert task_metadata(task)["motivo_rejeicao"] == "pedido_recusado"


async def test_llm_error_fails(make_app: AppFactory) -> None:
    llm = FakeLLMClient(script=[LLMOutputError("x")])
    task = await send_message(make_app(llm), BASE_URL, text=PERGUNTA, api_key=API_KEY)
    assert task.status.state == TaskState.TASK_STATE_FAILED
    assert not artifact_data(task, RESPOSTA_ESPECIALISTA)


async def test_invalid_catalog_fails_task(make_app: AppFactory) -> None:
    task = await send_message(
        make_app(catalog_path="nao-existe.yaml"), BASE_URL, text=PERGUNTA, api_key=API_KEY
    )
    assert task.status.state == TaskState.TASK_STATE_FAILED


def _rpc() -> dict[str, object]:
    return {
        "jsonrpc": "2.0",
        "id": "1",
        "method": "SendMessage",
        "params": {
            "message": {
                "messageId": str(uuid.uuid4()),
                "role": "ROLE_USER",
                "parts": [{"text": PERGUNTA}],
            }
        },
    }


async def test_auth_and_version_are_required(make_app: AppFactory) -> None:
    transport = httpx.ASGITransport(app=make_app())
    async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as c:
        no_key = await c.post("/a2a/v1", json=_rpc(), headers={"A2A-Version": "1.0"})
        assert no_key.status_code == 401
        no_version = await c.post("/a2a/v1", json=_rpc(), headers={"X-API-Key": API_KEY})
        assert no_version.json()["error"]["code"] == -32009
