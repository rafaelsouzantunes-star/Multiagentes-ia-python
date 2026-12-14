"""AgentExecutor do Especialista Comercial (mesmo ciclo de vida do pacote comum)."""

from __future__ import annotations

from agents_common.a2a.specialist import SpecialistExecutor

from commercial_agent.domain.commercial_service import CommercialService


class CommercialExecutor(SpecialistExecutor):
    """Task → WORKING → artefato ``resposta-especialista`` → COMPLETED/REJECTED/FAILED."""

    def __init__(self, service: CommercialService) -> None:
        super().__init__(service)
