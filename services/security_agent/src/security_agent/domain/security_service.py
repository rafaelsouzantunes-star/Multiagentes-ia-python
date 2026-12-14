"""Serviço de domínio do Especialista em Segurança da Informação."""

from __future__ import annotations

from importlib import resources

from agents_common.a2a.messages import ConsultaEspecialista, ResultadoEspecialista
from agents_common.a2a.skills import pick_skill
from agents_common.llm import LLMClient, LLMUsage, untrusted_block

from security_agent.a2a.card import SKILLS


def load_system_prompt() -> str:
    return (
        resources.files("security_agent.prompts").joinpath("system.md").read_text(encoding="utf-8")
    )


class SecurityService:
    """Responde perguntas de segurança via LLM (saída validada por ``ResultadoEspecialista``)."""

    def __init__(self, llm: LLMClient, system_prompt: str | None = None) -> None:
        self._llm = llm
        self._system_prompt = system_prompt or load_system_prompt()

    def skill_for(self, consulta: ConsultaEspecialista) -> str | None:
        return pick_skill(SKILLS, consulta.pergunta, consulta.skill_sugerida)

    async def responder(
        self, consulta: ConsultaEspecialista
    ) -> tuple[ResultadoEspecialista, LLMUsage]:
        content = untrusted_block("PERGUNTA", consulta.pergunta)
        return await self._llm.generate_structured(
            self._system_prompt, content, ResultadoEspecialista
        )
