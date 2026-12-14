"""Infraestrutura A2A dos especialistas: executor de tarefas e montagem do servidor.

Não contém lógica de negócio: cada especialista injeta o seu ``SpecialistService``.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from typing import Any, Protocol

from a2a.helpers.proto_helpers import (
    get_data_parts,
    get_message_text,
    new_data_part,
    new_task_from_user_message,
    new_text_message,
    new_text_part,
)
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import (
    add_a2a_routes_to_fastapi,
    create_agent_card_routes,
    create_jsonrpc_routes,
)
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types import AgentCard, Role, TaskState
from fastapi import FastAPI
from pydantic import ValidationError
from starlette.middleware import Middleware

from agents_common.a2a.auth import A2A_RPC_PATH, ApiKeyMiddleware
from agents_common.a2a.messages import (
    RESPOSTA_ESPECIALISTA,
    ConsultaEspecialista,
    MotivoRejeicao,
    ResultadoEspecialista,
)
from agents_common.llm.base import LLMError, LLMUsage
from agents_common.observability.correlation import parse_correlation_id, set_correlation_id
from agents_common.observability.logging import get_logger
from agents_common.observability.redaction import redact

logger = get_logger(__name__)

FAILED_MESSAGE = "Não foi possível processar a consulta no momento."


class SpecialistService(Protocol):
    """Contrato do serviço de domínio de um especialista."""

    async def responder(
        self, consulta: ConsultaEspecialista
    ) -> tuple[ResultadoEspecialista, LLMUsage]: ...

    def skill_for(self, consulta: ConsultaEspecialista) -> str | None: ...


@dataclass(frozen=True)
class SpecialistOutcome:
    """Resultado de uma consulta já mapeado para o ciclo de vida A2A."""

    estado: TaskState
    resultado: ResultadoEspecialista | None
    motivo_rejeicao: MotivoRejeicao | None
    skill_id: str | None
    usage: LLMUsage | None

    @property
    def estado_nome(self) -> str:
        return str(TaskState.Name(self.estado)).removeprefix("TASK_STATE_")


async def run_specialist(
    service: SpecialistService, consulta: ConsultaEspecialista
) -> SpecialistOutcome:
    """Executa a consulta e decide o estado terminal (COMPLETED / REJECTED / FAILED)."""
    skill_id = service.skill_for(consulta)
    try:
        resultado, usage = await service.responder(consulta)
    except LLMError as exc:
        logger.warning("especialista_falhou", erro=type(exc).__name__)
        return SpecialistOutcome(TaskState.TASK_STATE_FAILED, None, None, skill_id, None)

    if resultado.pedido_recusado:
        motivo: MotivoRejeicao | None = MotivoRejeicao.PEDIDO_RECUSADO
        estado = TaskState.TASK_STATE_REJECTED
    elif not resultado.no_dominio:
        motivo = MotivoRejeicao.FORA_DO_DOMINIO
        estado = TaskState.TASK_STATE_REJECTED
    else:
        motivo = None
        estado = TaskState.TASK_STATE_COMPLETED
    return SpecialistOutcome(estado, resultado, motivo, skill_id, usage)


def _consulta_from_context(context: RequestContext) -> ConsultaEspecialista:
    message = context.message
    if message is None:
        raise ValueError("mensagem ausente")
    for data in get_data_parts(message.parts):
        if isinstance(data, dict) and "pergunta" in data:
            allowed = {k: v for k, v in data.items() if k in ConsultaEspecialista.model_fields}
            return ConsultaEspecialista.model_validate(allowed)
    return ConsultaEspecialista(pergunta=get_message_text(message))


def _correlation_from_context(context: RequestContext) -> str | None:
    headers: dict[str, Any] = (
        context.call_context.state.get("headers", {}) if (context.call_context) else {}
    )
    from_header = parse_correlation_id(headers.get("x-correlation-id"))
    if from_header:
        return from_header
    message = context.message
    if message is not None and message.HasField("metadata"):
        value = message.metadata.fields.get("correlation_id")
        if value is not None:
            return parse_correlation_id(value.string_value)
    return None


class SpecialistExecutor(AgentExecutor):
    """``AgentExecutor`` padrão: Task → WORKING → artefato → COMPLETED/REJECTED/FAILED."""

    def __init__(self, service: SpecialistService) -> None:
        self._service = service

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        correlation_id = _correlation_from_context(context) or str(uuid.uuid4())
        set_correlation_id(correlation_id)
        started = time.perf_counter()

        if context.message is None:
            raise ValueError("mensagem A2A ausente")
        task = context.current_task or new_task_from_user_message(context.message)
        await event_queue.enqueue_event(task)
        updater = TaskUpdater(event_queue, task.id, task.context_id)
        await updater.start_work()

        try:
            consulta = _consulta_from_context(context)
        except (ValidationError, ValueError):
            logger.warning("a2a_entrada_invalida", task_id=task.id)
            await updater.update_status(
                TaskState.TASK_STATE_FAILED,
                message=new_text_message(FAILED_MESSAGE, role=Role.ROLE_AGENT),
                metadata={"correlation_id": correlation_id},
            )
            return

        outcome = await run_specialist(self._service, consulta)
        metadata: dict[str, Any] = {"correlation_id": correlation_id}
        if outcome.skill_id:
            metadata["skill_id"] = outcome.skill_id
        if outcome.usage:
            metadata["llm_tokens"] = {
                "input": outcome.usage.input_tokens,
                "output": outcome.usage.output_tokens,
            }
        if outcome.motivo_rejeicao:
            metadata["motivo_rejeicao"] = outcome.motivo_rejeicao.value

        if outcome.resultado is not None:
            await updater.add_artifact(
                [
                    new_data_part(outcome.resultado.model_dump(mode="json")),
                    new_text_part(outcome.resultado.resposta),
                ],
                name=RESPOSTA_ESPECIALISTA,
            )
        message = (
            new_text_message(FAILED_MESSAGE, role=Role.ROLE_AGENT)
            if outcome.estado == TaskState.TASK_STATE_FAILED
            else None
        )
        await updater.update_status(outcome.estado, message=message, metadata=metadata)

        logger.info(
            "a2a_tarefa",
            task_id=task.id,
            estado=outcome.estado_nome,
            skill_id=outcome.skill_id,
            motivo_rejeicao=outcome.motivo_rejeicao,
            duracao_ms=int((time.perf_counter() - started) * 1000),
            tokens_entrada=outcome.usage.input_tokens if outcome.usage else 0,
            tokens_saida=outcome.usage.output_tokens if outcome.usage else 0,
            pergunta=redact(consulta.pergunta),
        )

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        task = context.current_task
        if task is None or not context.task_id:
            return
        updater = TaskUpdater(event_queue, task.id, task.context_id)
        await updater.cancel()
        logger.info("a2a_tarefa_cancelada", task_id=task.id)


def mount_a2a(
    app: FastAPI,
    *,
    card: AgentCard,
    executor: AgentExecutor,
    api_key: str | None,
) -> None:
    """Publica o Agent Card e o endpoint JSON-RPC ``/a2a/v1`` (autenticado por API key).

    O próprio SDK exige ``A2A-Version: 1.0`` (sem ele responde ``VersionNotSupportedError``).
    """
    handler = DefaultRequestHandler(
        agent_executor=executor,
        task_store=InMemoryTaskStore(),
        agent_card=card,
    )
    add_a2a_routes_to_fastapi(
        app,
        agent_card_routes=create_agent_card_routes(card),
        jsonrpc_routes=create_jsonrpc_routes(handler, rpc_url=A2A_RPC_PATH),
    )
    # Anexado ao fim da lista => fica *dentro* do middleware de correlação.
    app.user_middleware.append(
        Middleware(ApiKeyMiddleware, path_prefix=A2A_RPC_PATH, expected_key=api_key)
    )
