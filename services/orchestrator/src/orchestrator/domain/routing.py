"""Roteamento por LLM com saída estruturada, nova tentativa e fallback (research.md R3)."""

from __future__ import annotations

from dataclasses import dataclass, field
from importlib import resources

from agents_common.llm import LLMClient, LLMOutputError, LLMUsage, untrusted_block
from agents_common.observability.logging import get_logger

from orchestrator.domain.enums import Categoria
from orchestrator.domain.routing_models import RoutingDecision

logger = get_logger(__name__)

FALLBACK_ANSWER = (
    "Recebi a sua mensagem, mas não consegui identificar com segurança como ajudar desta vez. "
    "Pode reformular a pergunta com mais detalhes? Se preferir, procure a central de suporte "
    "pelo portal do cliente."
)
FORCE_DIRECT_NOTE = (
    "\n\n## Atenção\n\nNesta mensagem **nenhum especialista está disponível**: classifique como "
    "`suporte_geral` (ou `fora_de_escopo`) e responda diretamente em `resposta_direta`."
)


@dataclass(frozen=True)
class SkillResumo:
    id: str
    nome: str
    descricao: str
    exemplos: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class EspecialistaResumo:
    """Resumo de um especialista disponível, montado a partir do Agent Card."""

    nome: str
    descricao: str
    skills: list[SkillResumo] = field(default_factory=list)


@dataclass(frozen=True)
class RoutingResult:
    decision: RoutingDecision
    usage: LLMUsage | None
    fallback: bool


def load_prompt(name: str) -> str:
    return resources.files("orchestrator.prompts").joinpath(name).read_text(encoding="utf-8")


def format_specialists(especialistas: list[EspecialistaResumo]) -> str:
    if not especialistas:
        return "(nenhum especialista disponível no momento — responda diretamente)"
    blocks = []
    for esp in especialistas:
        lines = [f"- nome: `{esp.nome}` — {esp.descricao}"]
        for skill in esp.skills:
            exemplos = "; ".join(f'"{e}"' for e in skill.exemplos[:3])
            lines.append(f"  - skill `{skill.id}` ({skill.nome}): {skill.descricao}")
            if exemplos:
                lines.append(f"    exemplos: {exemplos}")
        blocks.append("\n".join(lines))
    return "\n".join(blocks)


class Router:
    """Classifica a pergunta com uma chamada ao LLM (que já traz a resposta direta)."""

    def __init__(self, llm: LLMClient, prompt_template: str | None = None) -> None:
        self._llm = llm
        self._template = prompt_template or load_prompt("router.md")

    def system_prompt(self, especialistas: list[EspecialistaResumo], force_direct: bool) -> str:
        prompt = self._template.replace("{{ESPECIALISTAS}}", format_specialists(especialistas))
        return prompt + (FORCE_DIRECT_NOTE if force_direct else "")

    @staticmethod
    def user_content(pergunta: str, nome: str) -> str:
        return "\n\n".join(
            [
                untrusted_block("NOME_DO_USUARIO", nome),
                untrusted_block("PERGUNTA", pergunta),
            ]
        )

    async def decide(
        self,
        pergunta: str,
        nome: str,
        especialistas: list[EspecialistaResumo],
        *,
        force_direct: bool = False,
    ) -> RoutingResult:
        """Decide a rota. ``LLMUnavailableError`` é propagado (vira 503 na API)."""
        system = self.system_prompt([] if force_direct else especialistas, force_direct)
        content = self.user_content(pergunta, nome)
        usage: LLMUsage | None = None
        for attempt in (1, 2):
            try:
                decision, call_usage = await self._llm.generate_structured(
                    system, content, RoutingDecision
                )
            except LLMOutputError:
                logger.warning("roteamento_saida_invalida", tentativa=attempt)
                continue
            usage = call_usage if usage is None else usage + call_usage
            if force_direct and decision.especialistas:
                logger.warning("roteamento_delegou_sem_especialistas", tentativa=attempt)
                continue
            logger.info(
                "roteamento_decidido",
                categoria=decision.categoria.value,
                especialistas=decision.especialistas,
                justificativa=decision.justificativa,
            )
            return RoutingResult(decision=decision, usage=usage, fallback=False)

        logger.warning("roteamento_fallback")
        fallback = RoutingDecision(
            categoria=Categoria.SUPORTE_GERAL,
            especialistas=[],
            resposta_direta=FALLBACK_ANSWER,
            justificativa="fallback após saída inválida do modelo",
        )
        return RoutingResult(decision=fallback, usage=usage, fallback=True)
