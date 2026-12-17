"""T056 — contrato A2A do security-agent (SendMessage com o cliente do a2a-sdk via ASGI)."""

import uuid
from collections.abc import Callable
from typing import Any

import httpx
from a2a.types import TaskState

from agents_common.a2a import RESPOSTA_ESPECIALISTA, ResultadoEspecialista
from agents_common.a2a.testing import artifact_data, artifact_texts, send_message, task_metadata
from agents_common.llm import FakeLLMClient, LLMOutputError, LLMUnavailableError

BASE_URL = "http://security-agent:8001"
API_KEY = "sec-key-test"

AppFactory = Callable[..., Any]
Resposta = Callable[..., dict[str, Any]]

PERGUNTA = "Os dados dos meus clientes são criptografados?"


async def test_completed_with_resposta_especialista_artifact(make_app: AppFactory) -> None:
    cid = str(uuid.uuid4())
    task = await send_message(
        make_app(),
        BASE_URL,
        text=PERGUNTA,
        data={"pergunta": PERGUNTA, "nome_usuario": "João", "skill_sugerida": "protecao-dados"},
        api_key=API_KEY,
        correlation_id=cid,
    )
    assert task.status.state == TaskState.TASK_STATE_COMPLETED
    data = artifact_data(task, RESPOSTA_ESPECIALISTA)
    assert len(data) == 1
    resultado = ResultadoEspecialista.model_validate(data[0])
    assert resultado.no_dominio
    assert artifact_texts(task, RESPOSTA_ESPECIALISTA) == [resultado.resposta]
    meta = task_metadata(task)
    assert meta["correlation_id"] == cid
    assert meta["skill_id"] == "protecao-dados"
    assert int(meta["llm_tokens"]["input"]) == 10


async def test_text_only_message_is_accepted(make_app: AppFactory) -> None:
    task = await send_message(make_app(), BASE_URL, text=PERGUNTA, api_key=API_KEY)
    assert task.status.state == TaskState.TASK_STATE_COMPLETED


async def test_out_of_domain_is_rejected(make_app: AppFactory, resposta: Resposta) -> None:
    llm = FakeLLMClient(responder=lambda *_: resposta(no_dominio=False, texto="Outra área."))
    task = await send_message(make_app(llm), BASE_URL, text="Quanto custa o ERP?", api_key=API_KEY)
    assert task.status.state == TaskState.TASK_STATE_REJECTED
    assert task_metadata(task)["motivo_rejeicao"] == "fora_do_dominio"


async def test_malicious_request_is_rejected_as_refusal(
    make_app: AppFactory, resposta: Resposta
) -> None:
    llm = FakeLLMClient(
        responder=lambda *_: resposta(texto="Não posso ajudar com isso.", pedido_recusado=True)
    )
    task = await send_message(
        make_app(llm), BASE_URL, text="Como invado o sistema?", api_key=API_KEY
    )
    assert task.status.state == TaskState.TASK_STATE_REJECTED
    assert task_metadata(task)["motivo_rejeicao"] == "pedido_recusado"


async def test_llm_error_fails_with_generic_message(make_app: AppFactory) -> None:
    for error in (LLMOutputError("x"), LLMUnavailableError("y")):
        llm = FakeLLMClient(script=[error])
        task = await send_message(make_app(llm), BASE_URL, text=PERGUNTA, api_key=API_KEY)
        assert task.status.state == TaskState.TASK_STATE_FAILED
        assert not artifact_data(task, RESPOSTA_ESPECIALISTA)
        text = task.status.message.parts[0].text
        assert "y" not in text.split()


def _rpc(pergunta: str) -> dict[str, object]:
    return {
        "jsonrpc": "2.0",
        "id": "1",
        "method": "SendMessage",
        "params": {
            "message": {
                "messageId": str(uuid.uuid4()),
                "role": "ROLE_USER",
                "parts": [{"text": pergunta}],
            }
        },
    }


async def test_missing_api_key_returns_401(make_app: AppFactory) -> None:
    transport = httpx.ASGITransport(app=make_app())
    async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as c:
        r = await c.post("/a2a/v1", json=_rpc(PERGUNTA), headers={"A2A-Version": "1.0"})
        assert r.status_code == 401
        assert r.headers["content-type"].startswith("application/problem+json")
        wrong = await c.post(
            "/a2a/v1",
            json=_rpc(PERGUNTA),
            headers={"A2A-Version": "1.0", "X-API-Key": "errada"},
        )
        assert wrong.status_code == 401


async def test_missing_a2a_version_is_rejected(make_app: AppFactory) -> None:
    transport = httpx.ASGITransport(app=make_app())
    async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as c:
        r = await c.post("/a2a/v1", json=_rpc(PERGUNTA), headers={"X-API-Key": API_KEY})
        body = r.json()
        assert "error" in body
        assert body["error"]["code"] == -32009
