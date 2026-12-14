"""Porta de delegação a especialistas (implementada pelo cliente A2A)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from agents_common.a2a.messages import ConsultaEspecialista, MotivoRejeicao, ResultadoEspecialista

from orchestrator.api.schemas import AgenteConsultado
from orchestrator.domain.enums import EstadoTarefa
from orchestrator.domain.routing import EspecialistaResumo


@dataclass(frozen=True)
class DelegationResult:
    agente: AgenteConsultado
    resultado: ResultadoEspecialista | None = None
    motivo_rejeicao: MotivoRejeicao | None = None

    @property
    def estado(self) -> EstadoTarefa:
        return self.agente.estado


class SpecialistGateway(Protocol):
    def available_specialists(self) -> list[EspecialistaResumo]:
        """Especialistas disponíveis (para o prompt de roteamento)."""
        ...

    async def delegate(
        self,
        agente: str,
        consulta: ConsultaEspecialista,
        *,
        correlation_id: str,
        deadline: float,
    ) -> DelegationResult:
        """Delega a consulta. ``deadline`` é um instante de ``time.monotonic()``."""
        ...


class NoopGateway:
    """Gateway sem especialistas: toda delegação resulta em INDISPONIVEL."""

    def available_specialists(self) -> list[EspecialistaResumo]:
        return []

    async def delegate(
        self,
        agente: str,
        consulta: ConsultaEspecialista,
        *,
        correlation_id: str,
        deadline: float,
    ) -> DelegationResult:
        return DelegationResult(
            agente=AgenteConsultado(agente=agente, estado=EstadoTarefa.INDISPONIVEL, duracao_ms=0)
        )
