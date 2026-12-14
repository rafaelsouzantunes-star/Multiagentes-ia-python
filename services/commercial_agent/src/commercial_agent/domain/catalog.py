"""Catálogo comercial curado (data-model.md: CatalogoComercial) — schema e loader."""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator


class CatalogError(Exception):
    """Catálogo ausente ou inválido."""


class Modalidade(StrEnum):
    ASSINATURA_MENSAL = "assinatura_mensal"
    ASSINATURA_ANUAL = "assinatura_anual"
    LICENCA_PERPETUA = "licenca_perpetua"
    SOB_CONSULTA = "sob_consulta"


class Plano(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nome: str = Field(min_length=1)
    modalidade: Modalidade
    preco: Decimal | None = Field(default=None, ge=0, description="null = sob consulta")
    moeda: Literal["BRL"] = "BRL"
    inclui: list[str] = Field(default_factory=list)


class Produto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z][a-z0-9-]+$")
    nome: str = Field(min_length=1)
    descricao: str = Field(min_length=1)
    publico_alvo: str = Field(min_length=1)
    planos: list[Plano] = Field(min_length=1)


class CanalContato(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tipo: Literal["email", "telefone", "formulario", "demonstracao"]
    valor: str = Field(min_length=1)


class CatalogoComercial(BaseModel):
    model_config = ConfigDict(extra="forbid")

    produtos: list[Produto] = Field(min_length=1)
    canais: list[CanalContato] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_ids(self) -> CatalogoComercial:
        ids = [p.id for p in self.produtos]
        if len(ids) != len(set(ids)):
            raise ValueError("ids de produto duplicados")
        return self

    def precos(self) -> set[Decimal]:
        """Todos os preços oficiais (normalizados com 2 casas)."""
        return {
            plano.preco.quantize(Decimal("0.01"))
            for produto in self.produtos
            for plano in produto.planos
            if plano.preco is not None
        }

    def to_yaml(self) -> str:
        data = self.model_dump(mode="json")
        return yaml.safe_dump(data, allow_unicode=True, sort_keys=False)

    def canais_texto(self) -> str:
        return "; ".join(f"{c.tipo}: {c.valor}" for c in self.canais)


def load_catalog(path: str | Path) -> CatalogoComercial:
    try:
        raw = Path(path).read_text(encoding="utf-8")
        data = yaml.safe_load(raw)
        return CatalogoComercial.model_validate(data)
    except FileNotFoundError as exc:
        raise CatalogError(f"catálogo não encontrado: {path}") from exc
    except (yaml.YAMLError, ValidationError) as exc:
        raise CatalogError(f"catálogo inválido: {exc}") from exc
