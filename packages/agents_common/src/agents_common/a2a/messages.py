"""Mensagens trocadas via A2A entre Orquestrador e especialistas (data-model.md)."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

RESPOSTA_ESPECIALISTA = "resposta-especialista"


class Confianca(StrEnum):
    ALTA = "alta"
    MEDIA = "media"
    BAIXA = "baixa"


class MotivoRejeicao(StrEnum):
    """Motivo informado em ``task.metadata.motivo_rejeicao`` quando o estado é REJECTED."""

    FORA_DO_DOMINIO = "fora_do_dominio"
    PEDIDO_RECUSADO = "pedido_recusado"


Pergunta = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
NomeUsuario = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class ConsultaEspecialista(BaseModel):
    """Entrada de uma tarefa delegada (DataPart da mensagem A2A / corpo de /v1/consultas)."""

    model_config = ConfigDict(extra="forbid")

    pergunta: Pergunta
    nome_usuario: NomeUsuario | None = None
    skill_sugerida: str | None = Field(default=None, max_length=60)


class ResultadoEspecialista(BaseModel):
    """Artefato ``resposta-especialista`` (DataPart). Também é a saída estruturada do LLM.

    ``pedido_recusado`` é uma extensão compatível do contrato: indica que o pedido foi
    recusado por ser malicioso/indevido (task REJECTED com motivo ``pedido_recusado``).
    """

    no_dominio: bool = Field(description="true se a pergunta pertence ao domínio do especialista")
    resposta: str = Field(min_length=1, max_length=6000, description="Resposta em pt-BR")
    proximos_passos: list[str] = Field(default_factory=list, max_length=5)
    confianca: Confianca = Field(description="Autoavaliação: alta, media ou baixa")
    pedido_recusado: bool = Field(
        default=False,
        description="true se o pedido foi recusado por facilitar ataque, fraude ou abuso",
    )
