"""Consolidação das respostas de vários especialistas (categoria ``multipla``)."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from agents_common.a2a.messages import ResultadoEspecialista
from agents_common.llm import LLMClient, LLMError, LLMUsage, untrusted_block
from agents_common.observability.logging import get_logger
from orchestrator.domain.atendimento_service import concatenate_results
from orchestrator.domain.routing import load_prompt

logger = get_logger(__name__)


class RespostaConsolidada(BaseModel):
    resposta: str = Field(min_length=1, description="Resposta única em pt-BR, com o nome")
    proximos_passos: list[str] = Field(default_factory=list, description="Até 5 próximos passos")

    @field_validator("proximos_passos")
    @classmethod
    def _limit(cls, value: list[str]) -> list[str]:
        return [s.strip() for s in value if s.strip()][:5]


class LLMConsolidator:
    """Combina os artefatos (tratados como dados) numa resposta; fallback: concatenação."""

    def __init__(self, llm: LLMClient, prompt: str | None = None) -> None:
        self._llm = llm
        self._prompt = prompt or load_prompt("consolidation.md")

    @staticmethod
    def user_content(
        nome: str, pergunta: str, resultados: list[tuple[str, ResultadoEspecialista]]
    ) -> str:
        blocks = [untrusted_block("NOME_DO_USUARIO", nome), untrusted_block("PERGUNTA", pergunta)]
        for agente, resultado in resultados:
            texto = resultado.resposta
            if resultado.proximos_passos:
                texto += "\nPróximos passos sugeridos: " + "; ".join(resultado.proximos_passos)
            blocks.append(untrusted_block(f"RESPOSTA_{agente.upper()}", texto))
        return "\n\n".join(blocks)

    async def consolidate(
        self,
        nome: str,
        pergunta: str,
        resultados: list[tuple[str, ResultadoEspecialista]],
    ) -> tuple[str, list[str], LLMUsage | None]:
        try:
            saida, usage = await self._llm.generate_structured(
                self._prompt, self.user_content(nome, pergunta, resultados), RespostaConsolidada
            )
        except LLMError as exc:
            logger.warning("consolidacao_fallback", erro=type(exc).__name__)
            texto, passos = concatenate_results(resultados)
            return texto, passos, None
        return saida.resposta, saida.proximos_passos, usage
