"""Cliente A2A do Orquestrador: delega consultas aos especialistas com resiliência.

Política (contracts/a2a-protocol.md §7): timeout por chamada, retentativa com backoff
exponencial + jitter apenas em erros transitórios, prazo total do atendimento e
mapeamento de estados (§6).
"""

from __future__ import annotations

import asyncio
import random
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx
from a2a.client import A2AClientError, A2AClientTimeoutError, ClientCallContext, ClientConfig
from a2a.client.client_factory import ClientFactory
from a2a.helpers.proto_helpers import get_data_parts, new_data_part, new_text_part
from a2a.types import (
    CancelTaskRequest,
    Message,
    Role,
    SendMessageConfiguration,
    SendMessageRequest,
    Task,
    TaskState,
)
from a2a.utils.errors import A2AError
from google.protobuf.json_format import MessageToDict
from google.protobuf.struct_pb2 import Struct
from pydantic import ValidationError

from agents_common.a2a import (
    API_KEY_HEADER,
    RESPOSTA_ESPECIALISTA,
    ConsultaEspecialista,
    MotivoRejeicao,
    ResultadoEspecialista,
)
from agents_common.observability.correlation import CORRELATION_HEADER
from agents_common.observability.logging import get_logger
from orchestrator.a2a.registry import RegistryEntry, SpecialistRegistry
from orchestrator.api.schemas import AgenteConsultado
from orchestrator.domain.enums import EstadoTarefa
from orchestrator.domain.gateway import DelegationResult
from orchestrator.domain.routing import EspecialistaResumo

logger = get_logger(__name__)

TRANSIENT_STATUS = frozenset({502, 503, 504})
AUTH_STATUS = frozenset({401, 403})
MIN_ATTEMPT_SECONDS = 0.05

STATE_MAP: dict[int, EstadoTarefa] = {
    TaskState.TASK_STATE_COMPLETED: EstadoTarefa.COMPLETED,
    TaskState.TASK_STATE_REJECTED: EstadoTarefa.REJECTED,
    TaskState.TASK_STATE_FAILED: EstadoTarefa.FAILED,
    TaskState.TASK_STATE_CANCELED: EstadoTarefa.CANCELED,
}


class _TransientError(Exception):
    pass


class _AuthError(Exception):
    pass


class _DeadlineError(Exception):
    pass


@dataclass(frozen=True)
class _SendOutcome:
    task: Task
    attempts: int


def classify(exc: BaseException) -> type[Exception] | None:
    """Classifica erros do cliente A2A: transitório, autenticação ou definitivo (None)."""
    if isinstance(exc, A2AClientTimeoutError | TimeoutError):
        return _TransientError
    cause = exc.__cause__
    if isinstance(cause, httpx.HTTPStatusError):
        code = cause.response.status_code
        if code in AUTH_STATUS:
            return _AuthError
        if code in TRANSIENT_STATUS:
            return _TransientError
        return None
    if isinstance(cause, httpx.TimeoutException | httpx.TransportError):
        return _TransientError
    if isinstance(exc, A2AClientError) and "Network communication error" in str(exc):
        return _TransientError
    return None


def _metadata(task: Task) -> dict[str, Any]:
    if not task.HasField("metadata"):
        return {}
    data: dict[str, Any] = MessageToDict(task.metadata)
    return data


def _resultado(task: Task) -> ResultadoEspecialista | None:
    for artifact in task.artifacts:
        if artifact.name != RESPOSTA_ESPECIALISTA:
            continue
        for data in get_data_parts(artifact.parts):
            if isinstance(data, dict):
                return ResultadoEspecialista.model_validate(data)
    return None


class A2ASpecialistGateway:
    """Implementa ``SpecialistGateway`` sobre o a2a-sdk (JSON-RPC, SendMessage bloqueante)."""

    def __init__(
        self,
        registry: SpecialistRegistry,
        http_client: httpx.AsyncClient,
        *,
        api_key_for: Callable[[str], str | None],
        timeout_seconds: float = 15.0,
        max_retries: int = 2,
        backoff_initial: float = 0.5,
    ) -> None:
        self._registry = registry
        self._http = http_client
        self._api_key_for = api_key_for
        self._timeout = timeout_seconds
        self._max_retries = max_retries
        self._backoff_initial = backoff_initial
        self._factory = ClientFactory(ClientConfig(httpx_client=http_client, streaming=False))

    def available_specialists(self) -> list[EspecialistaResumo]:
        return self._registry.summaries()

    async def delegate(
        self,
        agente: str,
        consulta: ConsultaEspecialista,
        *,
        correlation_id: str,
        deadline: float,
    ) -> DelegationResult:
        started = time.perf_counter()
        entry = self._registry.get_available(agente)
        if entry is None or entry.card is None:
            logger.warning("delegacao_sem_especialista", agente=agente)
            return self._result(agente, EstadoTarefa.INDISPONIVEL, started, attempts=0)

        try:
            outcome = await self._send_with_retry(entry, consulta, correlation_id, deadline)
        except _AuthError:
            logger.error("delegacao_nao_autorizada", agente=agente)
            return self._result(agente, EstadoTarefa.FAILED, started, attempts=1)
        except _TransientError as exc:
            self._registry.mark_unavailable(agente)
            return self._result(
                agente, EstadoTarefa.INDISPONIVEL, started, attempts=exc.args[0] if exc.args else 0
            )
        except _DeadlineError:
            return self._result(agente, EstadoTarefa.CANCELED, started, attempts=0)
        except (A2AError, ValueError) as exc:
            logger.warning("delegacao_erro", agente=agente, erro=type(exc).__name__)
            return self._result(agente, EstadoTarefa.FAILED, started, attempts=1)

        return await self._map_task(agente, entry, outcome, started, correlation_id)

    async def _send_with_retry(
        self,
        entry: RegistryEntry,
        consulta: ConsultaEspecialista,
        correlation_id: str,
        deadline: float,
    ) -> _SendOutcome:
        if entry.card is None:
            raise RuntimeError(f"Agent Card de {entry.base_url} ainda não descoberto")
        client = self._factory.create(entry.card)
        request = self._build_request(consulta, correlation_id)
        headers = {CORRELATION_HEADER: correlation_id}
        api_key = self._api_key_for(entry.card.name)
        if api_key:
            headers[API_KEY_HEADER] = api_key

        attempt = 0
        while True:
            attempt += 1
            remaining = deadline - time.monotonic()
            if remaining < MIN_ATTEMPT_SECONDS:
                raise _DeadlineError()
            timeout = min(self._timeout, remaining)
            context = ClientCallContext(service_parameters=dict(headers), timeout=timeout)
            try:
                async with asyncio.timeout(timeout + 1.0):
                    async for event in client.send_message(request, context=context):
                        if event.HasField("task"):
                            return _SendOutcome(task=event.task, attempts=attempt)
                        raise ValueError("especialista respondeu sem task")
                raise ValueError("resposta A2A vazia")
            except (A2AError, TimeoutError) as exc:
                kind = classify(exc)
                if kind is _AuthError:
                    raise _AuthError() from exc
                if kind is not _TransientError:
                    raise
                if attempt > self._max_retries:
                    logger.warning(
                        "delegacao_transitoria_esgotada", agente=entry.name, tentativas=attempt
                    )
                    raise _TransientError(attempt) from exc
                delay = self._backoff_initial * (2 ** (attempt - 1))
                delay += random.uniform(0, self._backoff_initial)  # noqa: S311 - jitter
                if time.monotonic() + delay >= deadline:
                    raise _TransientError(attempt) from exc
                logger.info("delegacao_retentativa", agente=entry.name, tentativa=attempt)
                await asyncio.sleep(delay)

    @staticmethod
    def _build_request(consulta: ConsultaEspecialista, correlation_id: str) -> SendMessageRequest:
        metadata = Struct()
        metadata.update({"correlation_id": correlation_id})
        message = Message(
            message_id=str(uuid.uuid4()),
            role=Role.ROLE_USER,
            parts=[
                new_text_part(consulta.pergunta),
                new_data_part(consulta.model_dump(exclude_none=True)),
            ],
            metadata=metadata,
        )
        return SendMessageRequest(
            message=message,
            configuration=SendMessageConfiguration(
                accepted_output_modes=["application/json", "text/plain"],
                return_immediately=False,
            ),
        )

    async def _map_task(
        self,
        agente: str,
        entry: RegistryEntry,
        outcome: _SendOutcome,
        started: float,
        correlation_id: str,
    ) -> DelegationResult:
        task = outcome.task
        metadata = _metadata(task)
        skill_id = metadata.get("skill_id")
        estado = STATE_MAP.get(task.status.state)
        if estado is None:
            # Estado não terminal: tenta cancelar (best effort) e trata como cancelado.
            await self._cancel(entry, task, correlation_id)
            estado = EstadoTarefa.CANCELED

        resultado: ResultadoEspecialista | None = None
        motivo: MotivoRejeicao | None = None
        if estado in (EstadoTarefa.COMPLETED, EstadoTarefa.REJECTED):
            try:
                resultado = _resultado(task)
            except ValidationError:
                logger.warning("delegacao_artefato_invalido", agente=agente, task_id=task.id)
                estado, resultado = EstadoTarefa.FAILED, None
            if estado == EstadoTarefa.COMPLETED and resultado is None:
                logger.warning("delegacao_sem_artefato", agente=agente, task_id=task.id)
                estado = EstadoTarefa.FAILED
        if estado == EstadoTarefa.REJECTED:
            try:
                motivo = MotivoRejeicao(metadata.get("motivo_rejeicao", "fora_do_dominio"))
            except ValueError:
                motivo = MotivoRejeicao.FORA_DO_DOMINIO

        tokens = metadata.get("llm_tokens") or {}
        result = DelegationResult(
            agente=AgenteConsultado(
                agente=agente,
                skill_id=str(skill_id) if skill_id else None,
                task_id=task.id or None,
                estado=estado,
                duracao_ms=int((time.perf_counter() - started) * 1000),
            ),
            resultado=resultado,
            motivo_rejeicao=motivo,
        )
        logger.info(
            "delegacao",
            agente=agente,
            skill_id=result.agente.skill_id,
            task_id=result.agente.task_id,
            estado=estado.value,
            motivo_rejeicao=motivo.value if motivo else None,
            duracao_ms=result.agente.duracao_ms,
            tentativas=outcome.attempts,
            tokens_especialista_entrada=int(tokens.get("input", 0) or 0),
            tokens_especialista_saida=int(tokens.get("output", 0) or 0),
        )
        return result

    async def _cancel(self, entry: RegistryEntry, task: Task, correlation_id: str) -> None:
        if entry.card is None or not task.id:
            return
        headers = {CORRELATION_HEADER: correlation_id}
        api_key = self._api_key_for(entry.card.name)
        if api_key:
            headers[API_KEY_HEADER] = api_key
        try:
            client = self._factory.create(entry.card)
            await client.cancel_task(
                CancelTaskRequest(id=task.id),
                context=ClientCallContext(service_parameters=headers, timeout=2.0),
            )
        except (A2AError, httpx.HTTPError):
            logger.info("delegacao_cancelamento_ignorado", task_id=task.id)

    @staticmethod
    def _result(
        agente: str, estado: EstadoTarefa, started: float, *, attempts: int
    ) -> DelegationResult:
        result = DelegationResult(
            agente=AgenteConsultado(
                agente=agente,
                estado=estado,
                duracao_ms=int((time.perf_counter() - started) * 1000),
            )
        )
        logger.info(
            "delegacao",
            agente=agente,
            estado=estado.value,
            duracao_ms=result.agente.duracao_ms,
            tentativas=attempts,
        )
        return result
