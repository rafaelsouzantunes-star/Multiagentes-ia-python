"""Serviço do Especialista Comercial, com verificador pós-geração de valores (FR-013, SC-007)."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from importlib import resources

from agents_common.a2a.messages import Confianca, ConsultaEspecialista, ResultadoEspecialista
from agents_common.a2a.skills import pick_skill
from agents_common.llm import LLMClient, LLMUnavailableError, LLMUsage, untrusted_block
from agents_common.observability.logging import get_logger
from commercial_agent.a2a.card import SKILLS
from commercial_agent.domain.catalog import CatalogoComercial

logger = get_logger(__name__)

# R$ 1.234,56 | R$1234,56 | R$ 1234.56 | 1.234,56 reais | 99 reais
_MONEY = re.compile(
    r"R\$\s*(?P<a>\d[\d.,]*)|(?P<b>\d[\d.,]*)\s*(?:reais|BRL)\b",
    re.IGNORECASE,
)
_DISCOUNT = re.compile(r"\d+(?:[.,]\d+)?\s*%\s*(?:de\s+)?(?:desconto|off)", re.IGNORECASE)


def _to_decimal(raw: str) -> Decimal | None:
    value = raw.strip().rstrip(".,")
    if "," in value:  # formato brasileiro: 1.234,56
        value = value.replace(".", "").replace(",", ".")
    elif value.count(".") > 1 or re.fullmatch(r"\d{1,3}(\.\d{3})+", value):
        value = value.replace(".", "")  # 1.234 ou 1.234.567 (milhar)
    try:
        return Decimal(value).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None


def find_unlisted_values(text: str, allowed: set[Decimal]) -> list[str]:
    """Valores monetários e descontos no texto que não existem no catálogo."""
    problems: list[str] = []
    for match in _MONEY.finditer(text):
        raw = match.group("a") or match.group("b") or ""
        value = _to_decimal(raw)
        if value is None or value not in allowed:
            problems.append(match.group(0).strip())
    problems.extend(m.group(0) for m in _DISCOUNT.finditer(text))
    return problems


def load_system_prompt() -> str:
    return (
        resources.files("commercial_agent.prompts")
        .joinpath("system.md")
        .read_text(encoding="utf-8")
    )


class CommercialService:
    def __init__(
        self,
        llm: LLMClient,
        catalog: CatalogoComercial | None,
        system_prompt: str | None = None,
    ) -> None:
        self._llm = llm
        self._catalog = catalog
        self._system_prompt = system_prompt or load_system_prompt()

    @property
    def catalog(self) -> CatalogoComercial | None:
        return self._catalog

    def skill_for(self, consulta: ConsultaEspecialista) -> str | None:
        return pick_skill(SKILLS, consulta.pergunta, consulta.skill_sugerida)

    def _require_catalog(self) -> CatalogoComercial:
        if self._catalog is None:
            raise LLMUnavailableError("catálogo comercial indisponível")
        return self._catalog

    def user_content(self, consulta: ConsultaEspecialista) -> str:
        catalog = self._require_catalog()
        return "\n\n".join(
            [
                untrusted_block("CATALOGO", catalog.to_yaml()),
                untrusted_block("PERGUNTA", consulta.pergunta),
            ]
        )

    async def responder(
        self, consulta: ConsultaEspecialista
    ) -> tuple[ResultadoEspecialista, LLMUsage]:
        if self._catalog is None:
            raise LLMUnavailableError("catálogo comercial indisponível")
        resultado, usage = await self._llm.generate_structured(
            self._system_prompt, self.user_content(consulta), ResultadoEspecialista
        )
        return self.verify(resultado), usage

    def verify(self, resultado: ResultadoEspecialista) -> ResultadoEspecialista:
        """Bloqueia valores monetários/descontos ausentes do catálogo (nunca inventar preço)."""
        catalog = self._require_catalog()
        texto = " ".join([resultado.resposta, *resultado.proximos_passos])
        problemas = find_unlisted_values(texto, catalog.precos())
        if not problemas:
            return resultado
        logger.warning("verificador_precos_bloqueou", ocorrencias=len(problemas))
        return ResultadoEspecialista(
            no_dominio=resultado.no_dominio,
            pedido_recusado=resultado.pedido_recusado,
            resposta=(
                "Não encontrei no catálogo oficial a informação de valores ou condições que "
                "você pediu, e por isso não posso informá-la. A equipe comercial pode preparar "
                "uma proposta personalizada para o seu caso."
            ),
            proximos_passos=[
                "Solicite uma proposta comercial pelos nossos canais oficiais: "
                + self._require_catalog().canais_texto(),
                "Se preferir, agende uma demonstração para conhecer os planos.",
            ],
            confianca=Confianca.MEDIA,
        )
