"""Utilitários de teste A2A: cliente do a2a-sdk falando com uma app ASGI em processo.

Usado pelos testes de contrato A2A dos três agentes (nenhuma rede envolvida).
"""

from __future__ import annotations

import uuid
from typing import Any

import httpx
from a2a.client import ClientCallContext, ClientConfig
from a2a.client.client_factory import ClientFactory
from a2a.helpers.proto_helpers import get_data_parts, new_data_part, new_text_part
from a2a.types import Message, Role, SendMessageConfiguration, SendMessageRequest, Task
from google.protobuf.json_format import MessageToDict
from google.protobuf.struct_pb2 import Struct

from agents_common.a2a.auth import A2A_VERSION, A2A_VERSION_HEADER, AGENT_CARD_PATH, API_KEY_HEADER
from agents_common.a2a.card import card_from_dict
from agents_common.observability.correlation import CORRELATION_HEADER


def asgi_client(app: Any, base_url: str) -> httpx.AsyncClient:
    """Cliente httpx que entrega as requisições de ``base_url`` à app ASGI."""
    return httpx.AsyncClient(
        mounts={base_url: httpx.ASGITransport(app=app)},
        headers={A2A_VERSION_HEADER: A2A_VERSION},
    )


def build_message(
    text: str, data: dict[str, Any] | None = None, correlation_id: str | None = None
) -> SendMessageRequest:
    parts = [new_text_part(text)]
    if data is not None:
        parts.append(new_data_part(data))
    metadata = Struct()
    if correlation_id:
        metadata.update({"correlation_id": correlation_id})
    message = Message(
        message_id=str(uuid.uuid4()), role=Role.ROLE_USER, parts=parts, metadata=metadata
    )
    return SendMessageRequest(
        message=message,
        configuration=SendMessageConfiguration(
            accepted_output_modes=["application/json", "text/plain"], return_immediately=False
        ),
    )


async def send_message(
    app: Any,
    base_url: str,
    *,
    text: str,
    data: dict[str, Any] | None = None,
    api_key: str | None = None,
    correlation_id: str | None = None,
    timeout_seconds: float = 10.0,
) -> Task:
    """Descobre o card, envia ``SendMessage`` bloqueante e devolve a Task terminal."""
    async with asgi_client(app, base_url) as http:
        card_resp = await http.get(base_url + AGENT_CARD_PATH)
        card_resp.raise_for_status()
        card = card_from_dict(card_resp.json())
        client = ClientFactory(ClientConfig(httpx_client=http, streaming=False)).create(card)
        headers: dict[str, str] = {}
        if api_key:
            headers[API_KEY_HEADER] = api_key
        if correlation_id:
            headers[CORRELATION_HEADER] = correlation_id
        context = ClientCallContext(service_parameters=headers, timeout=timeout_seconds)
        request = build_message(text, data, correlation_id)
        async for event in client.send_message(request, context=context):
            if event.HasField("task"):
                return event.task
        raise AssertionError("o servidor A2A não devolveu uma task")


def task_metadata(task: Task) -> dict[str, Any]:
    if not task.HasField("metadata"):
        return {}
    data: dict[str, Any] = MessageToDict(task.metadata)
    return data


def artifact_data(task: Task, name: str) -> list[dict[str, Any]]:
    """DataParts (como dict) do artefato ``name``."""
    found: list[dict[str, Any]] = []
    for artifact in task.artifacts:
        if artifact.name == name:
            found.extend(d for d in get_data_parts(artifact.parts) if isinstance(d, dict))
    return found


def artifact_texts(task: Task, name: str) -> list[str]:
    return [
        part.text
        for artifact in task.artifacts
        if artifact.name == name
        for part in artifact.parts
        if part.HasField("text")
    ]
