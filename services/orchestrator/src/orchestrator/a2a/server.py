"""Agent Card e endpoint A2A do próprio Orquestrador (Princípio III: todo agente publica card)."""

from __future__ import annotations

import json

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
from a2a.server.tasks import TaskUpdater
from a2a.types import AgentCard, Role, TaskState
from pydantic import ValidationError

from agents_common.a2a import SkillSpec, build_agent_card
from agents_common.llm import LLMUnavailableError
from agents_common.observability.correlation import parse_correlation_id, set_correlation_id
from agents_common.observability.logging import get_logger

from orchestrator.api.schemas import SolicitacaoAtendimento
from orchestrator.config import AGENT_NAME, VERSION
from orchestrator.domain.atendimento_service import AtendimentoService

logger = get_logger(__name__)

ORCHESTRATOR_SKILLS = [
    SkillSpec(
        id="atendimento-suporte",
        name="Atendimento de suporte e dúvidas gerais",
        description=(
            "Recebe nome e pergunta, responde suporte de TI e dúvidas gerais e encaminha a "
            "especialistas quando necessário, retornando a RespostaEstruturada."
        ),
        tags=["suporte", "atendimento", "dúvidas", "helpdesk"],
        examples=[
            "Como redefino minha senha do portal?",
            "Qual o horário de atendimento do suporte?",
        ],
    )
]


def build_orchestrator_card(base_url: str) -> AgentCard:
    return build_agent_card(
        name=AGENT_NAME,
        description=(
            "Orquestrador de atendimento da empresa de TI. Responde suporte técnico e dúvidas "
            "gerais e delega a especialistas de segurança da informação e comercial, "
            "devolvendo uma resposta consolidada."
        ),
        version=VERSION,
        base_url=base_url,
        skills=ORCHESTRATOR_SKILLS,
    )


def _solicitacao(context: RequestContext) -> SolicitacaoAtendimento:
    message = context.message
    if message is None:
        raise ValueError("mensagem ausente")
    for data in get_data_parts(message.parts):
        if isinstance(data, dict) and "pergunta" in data:
            return SolicitacaoAtendimento.model_validate(
                {"nome": data.get("nome", "cliente"), "pergunta": data["pergunta"]}
            )
    return SolicitacaoAtendimento(nome="cliente", pergunta=get_message_text(message))


class OrchestratorExecutor(AgentExecutor):
    """Executa um atendimento completo e devolve a RespostaEstruturada como DataPart."""

    def __init__(self, service: AtendimentoService) -> None:
        self._service = service

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        headers = context.call_context.state.get("headers", {}) if context.call_context else {}
        correlation_id = parse_correlation_id(headers.get("x-correlation-id"))
        if correlation_id:
            set_correlation_id(correlation_id)
        if context.message is None:
            raise ValueError("mensagem A2A ausente")
        task = context.current_task or new_task_from_user_message(context.message)
        await event_queue.enqueue_event(task)
        updater = TaskUpdater(event_queue, task.id, task.context_id)
        await updater.start_work()

        try:
            solicitacao = _solicitacao(context)
            resposta = await self._service.atender(
                solicitacao, correlation_id or task.context_id
            )
        except (ValidationError, ValueError):
            await updater.update_status(
                TaskState.TASK_STATE_REJECTED,
                message=new_text_message("Entrada inválida.", role=Role.ROLE_AGENT),
            )
            return
        except LLMUnavailableError:
            await updater.update_status(
                TaskState.TASK_STATE_FAILED,
                message=new_text_message(
                    "Serviço de IA indisponível no momento.", role=Role.ROLE_AGENT
                ),
            )
            return

        payload = json.loads(resposta.model_dump_json())
        await updater.add_artifact(
            [new_data_part(payload), new_text_part(resposta.resposta)],
            name="resposta-estruturada",
        )
        await updater.update_status(TaskState.TASK_STATE_COMPLETED)
        logger.info("a2a_atendimento", task_id=task.id, status=resposta.status.value)

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        task = context.current_task
        if task is not None:
            await TaskUpdater(event_queue, task.id, task.context_id).cancel()
