"""Caso de uso principal: atender uma solicitação (rotear, delegar, consolidar, responder)."""

from __future__ import annotations

import asyncio
import time
from typing import Protocol

from agents_common.a2a.messages import ConsultaEspecialista, MotivoRejeicao, ResultadoEspecialista
from agents_common.llm import LLMUnavailableError, LLMUsage
from agents_common.observability.logging import get_logger
from agents_common.observability.redaction import redact

from orchestrator.api.schemas import AgenteConsultado, RespostaEstruturada, SolicitacaoAtendimento
from orchestrator.domain.enums import Categoria, EstadoTarefa
from orchestrator.domain.gateway import DelegationResult, SpecialistGateway
from orchestrator.domain.routing import Router, RoutingResult
from orchestrator.domain.status import (
    ORCHESTRATOR_AGENT,
    build_response,
    derive_status,
    personalize,
)

logger = get_logger(__name__)

UNAVAILABLE_ANSWER = (
    "No momento não consegui consultar a área especializada responsável pela sua pergunta. "
    "Por favor, tente novamente em alguns minutos."
)
UNAVAILABLE_STEPS = [
    "Tente novamente em alguns minutos.",
    "Se for urgente, procure a central de atendimento pelos canais oficiais da empresa.",
]
REFUSAL_ANSWER = (
    "Não posso ajudar com esse pedido, pois ele pode comprometer a segurança de pessoas ou "
    "sistemas. Se tiver dúvidas sobre como proteger a sua conta ou os seus dados, conte comigo."
)
AREA_LABELS = {
    "security-agent": "segurança da informação",
    "commercial-agent": "comercial",
}


class Consolidator(Protocol):
    async def consolidate(
        self,
        nome: str,
        pergunta: str,
        resultados: list[tuple[str, ResultadoEspecialista]],
    ) -> tuple[str, list[str], LLMUsage | None]:
        """Combina respostas de vários especialistas em um único texto + próximos passos."""
        ...


def concatenate_results(
    resultados: list[tuple[str, ResultadoEspecialista]],
) -> tuple[str, list[str]]:
    """Fallback de consolidação: concatenação ordenada das respostas COMPLETED."""
    partes = [r.resposta.strip() for _, r in resultados]
    passos = [p for _, r in resultados for p in r.proximos_passos]
    return "\n\n".join(partes), passos


class AtendimentoService:
    def __init__(
        self,
        *,
        router: Router,
        gateway: SpecialistGateway,
        request_deadline_seconds: float,
        consolidator: Consolidator | None = None,
    ) -> None:
        self._router = router
        self._gateway = gateway
        self._deadline_seconds = request_deadline_seconds
        self._consolidator = consolidator

    async def atender(
        self, solicitacao: SolicitacaoAtendimento, correlation_id: str
    ) -> RespostaEstruturada:
        """Atende a solicitação. Levanta ``LLMUnavailableError`` se o roteador não responder."""
        started = time.perf_counter()
        deadline = time.monotonic() + self._deadline_seconds
        nome, pergunta = solicitacao.nome, solicitacao.pergunta

        routing = await self._router.decide(
            pergunta, nome, self._gateway.available_specialists()
        )
        usage = routing.usage
        orquestrador = AgenteConsultado(
            agente=ORCHESTRATOR_AGENT,
            estado=EstadoTarefa.DIRETO,
            duracao_ms=_elapsed_ms(started),
        )
        decision = routing.decision

        if not decision.especialistas:
            response = build_response(
                nome=nome,
                pergunta=pergunta,
                correlation_id=correlation_id,
                categoria=decision.categoria,
                resposta=personalize(nome, decision.resposta_direta or ""),
                agentes=[orquestrador],
                status=derive_status(fallback=routing.fallback, delegated=[]),
                proximos_passos=decision.proximos_passos,
            )
            self._log(response, started, usage)
            return response

        consulta = ConsultaEspecialista(pergunta=pergunta, nome_usuario=nome)
        results = await self._delegate_all(
            decision.especialistas, consulta, correlation_id, deadline
        )
        response, extra_usage = await self._compose(
            nome=nome,
            pergunta=pergunta,
            correlation_id=correlation_id,
            routing=routing,
            orquestrador=orquestrador,
            results=results,
        )
        if extra_usage is not None:
            usage = extra_usage if usage is None else usage + extra_usage
        self._log(response, started, usage)
        return response

    async def _delegate_all(
        self,
        agentes: list[str],
        consulta: ConsultaEspecialista,
        correlation_id: str,
        deadline: float,
    ) -> list[DelegationResult]:
        tasks = {
            nome: asyncio.create_task(
                self._gateway.delegate(
                    nome, consulta, correlation_id=correlation_id, deadline=deadline
                )
            )
            for nome in agentes
        }
        remaining = max(deadline - time.monotonic(), 0.0)
        await asyncio.wait(tasks.values(), timeout=remaining)
        results: list[DelegationResult] = []
        for nome, task in tasks.items():
            if task.done() and not task.cancelled() and task.exception() is None:
                results.append(task.result())
                continue
            if not task.done():
                task.cancel()
                estado = EstadoTarefa.CANCELED
            else:
                logger.error("delegacao_erro_inesperado", agente=nome)
                estado = EstadoTarefa.FAILED
            results.append(
                DelegationResult(
                    agente=AgenteConsultado(
                        agente=nome,
                        estado=estado,
                        duracao_ms=int(self._deadline_seconds * 1000),
                    )
                )
            )
        return results

    async def _compose(
        self,
        *,
        nome: str,
        pergunta: str,
        correlation_id: str,
        routing: RoutingResult,
        orquestrador: AgenteConsultado,
        results: list[DelegationResult],
    ) -> tuple[RespostaEstruturada, LLMUsage | None]:
        decision = routing.decision
        categoria = decision.categoria
        agentes = [orquestrador, *(r.agente for r in results)]
        extra_usage: LLMUsage | None = None

        completed = [
            (r.agente.agente, r.resultado)
            for r in results
            if r.estado == EstadoTarefa.COMPLETED and r.resultado is not None
        ]
        recusas = [
            r
            for r in results
            if r.estado == EstadoTarefa.REJECTED
            and r.motivo_rejeicao == MotivoRejeicao.PEDIDO_RECUSADO
        ]
        fora_do_dominio = [
            r
            for r in results
            if r.estado == EstadoTarefa.REJECTED
            and r.motivo_rejeicao != MotivoRejeicao.PEDIDO_RECUSADO
        ]
        falhas = [r for r in results if r.estado not in (EstadoTarefa.COMPLETED, EstadoTarefa.REJECTED)]

        passos: list[str]
        if recusas:
            recusa = recusas[0].resultado
            texto = recusa.resposta if recusa else REFUSAL_ANSWER
            passos = recusa.proximos_passos if recusa else []
        elif len(completed) >= 2:
            if self._consolidator is not None:
                texto, passos, extra_usage = await self._consolidator.consolidate(
                    nome, pergunta, completed
                )
            else:
                texto, passos = concatenate_results(completed)
        elif len(completed) == 1:
            texto = completed[0][1].resposta
            passos = list(completed[0][1].proximos_passos)
        elif fora_do_dominio and not falhas:
            texto, passos, extra_usage, categoria = await self._answer_directly(nome, pergunta)
        else:
            texto, passos = UNAVAILABLE_ANSWER, list(UNAVAILABLE_STEPS)

        if completed and falhas:
            areas = ", ".join(AREA_LABELS.get(r.agente.agente, r.agente.agente) for r in falhas)
            texto += (
                f"\n\nObservação: não consegui consultar a área de {areas} agora; "
                "essa parte da sua pergunta pode ficar sem resposta completa."
            )
            passos.append("Para a parte não respondida, tente novamente em alguns minutos.")

        response = build_response(
            nome=nome,
            pergunta=pergunta,
            correlation_id=correlation_id,
            categoria=categoria,
            resposta=personalize(nome, texto),
            agentes=agentes,
            status=derive_status(fallback=routing.fallback, delegated=[r.estado for r in results]),
            proximos_passos=passos,
        )
        return response, extra_usage

    async def _answer_directly(
        self, nome: str, pergunta: str
    ) -> tuple[str, list[str], LLMUsage | None, Categoria]:
        """Especialista recusou por estar fora do domínio: responde como suporte geral."""
        try:
            routing = await self._router.decide(pergunta, nome, [], force_direct=True)
        except LLMUnavailableError:
            return UNAVAILABLE_ANSWER, list(UNAVAILABLE_STEPS), None, Categoria.SUPORTE_GERAL
        decision = routing.decision
        categoria = (
            decision.categoria
            if decision.categoria in (Categoria.SUPORTE_GERAL, Categoria.FORA_DE_ESCOPO)
            else Categoria.SUPORTE_GERAL
        )
        return decision.resposta_direta or "", decision.proximos_passos, routing.usage, categoria

    @staticmethod
    def _log(response: RespostaEstruturada, started: float, usage: LLMUsage | None) -> None:
        logger.info(
            "atendimento_concluido",
            atendimento_id=response.atendimento_id,
            categoria=response.categoria.value,
            status=response.status.value,
            agentes=[f"{a.agente}:{a.estado.value}" for a in response.agentes],
            latencia_ms=_elapsed_ms(started),
            tokens_entrada=usage.input_tokens if usage else 0,
            tokens_saida=usage.output_tokens if usage else 0,
            nome=redact(response.nome),
            pergunta=redact(response.pergunta),
        )


def _elapsed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)
