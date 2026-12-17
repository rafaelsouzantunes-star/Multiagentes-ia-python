"""Saída estruturada do LLM de roteamento (data-model.md: RoutingDecision)."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator, model_validator

from orchestrator.domain.enums import DIRECT_CATEGORIES, Categoria


class RoutingDecision(BaseModel):
    """Classificação da pergunta e, quando não há delegação, a resposta direta."""

    categoria: Categoria = Field(description="Categoria da pergunta")
    especialistas: list[str] = Field(
        default_factory=list,
        description=(
            "Nomes (campo 'nome') dos especialistas a consultar. Vazio para suporte_geral e "
            "fora_de_escopo; dois ou mais para multipla."
        ),
    )
    resposta_direta: str | None = Field(
        default=None,
        description="Resposta final em pt-BR, obrigatória quando 'especialistas' está vazio.",
    )
    proximos_passos: list[str] = Field(
        default_factory=list, description="Até 5 próximos passos para o usuário (opcional)."
    )
    justificativa: str = Field(default="", description="Motivo curto da classificação (log).")

    @field_validator("justificativa")
    @classmethod
    def _truncate_justificativa(cls, value: str) -> str:
        return value[:300]

    @field_validator("proximos_passos")
    @classmethod
    def _limit_steps(cls, value: list[str]) -> list[str]:
        return [s.strip() for s in value if s.strip()][:5]

    @field_validator("especialistas")
    @classmethod
    def _dedupe(cls, value: list[str]) -> list[str]:
        seen: list[str] = []
        for name in (v.strip() for v in value):
            if name and name not in seen:
                seen.append(name)
        return seen

    @model_validator(mode="after")
    def _consistency(self) -> RoutingDecision:
        if self.categoria in DIRECT_CATEGORIES:
            if self.especialistas:
                raise ValueError("suporte_geral/fora_de_escopo não delegam a especialistas")
            if not (self.resposta_direta and self.resposta_direta.strip()):
                raise ValueError("resposta_direta é obrigatória quando não há especialistas")
        elif self.categoria == Categoria.MULTIPLA:
            if len(self.especialistas) < 2:
                raise ValueError("categoria multipla exige dois ou mais especialistas")
        elif not self.especialistas:
            raise ValueError("categoria de especialista exige ao menos um especialista")
        return self
