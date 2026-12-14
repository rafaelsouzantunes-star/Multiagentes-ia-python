"""AgentExecutor do Especialista em Segurança (ciclo de vida padrão do pacote comum)."""

from __future__ import annotations

from agents_common.a2a.specialist import SpecialistExecutor

from security_agent.domain.security_service import SecurityService


class SecurityExecutor(SpecialistExecutor):
    """Task → WORKING → artefato ``resposta-especialista`` → COMPLETED/REJECTED/FAILED."""

    def __init__(self, service: SecurityService) -> None:
        super().__init__(service)
