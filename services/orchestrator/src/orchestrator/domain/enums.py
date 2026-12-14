"""Enumerações do atendimento (data-model.md, "Enumerações")."""

from __future__ import annotations

from enum import StrEnum


class Categoria(StrEnum):
    SUPORTE_GERAL = "suporte_geral"
    SEGURANCA_INFORMACAO = "seguranca_informacao"
    COMERCIAL = "comercial"
    MULTIPLA = "multipla"
    FORA_DE_ESCOPO = "fora_de_escopo"


class StatusAtendimento(StrEnum):
    CONCLUIDO = "concluido"
    PARCIAL = "parcial"
    FALHA = "falha"


class EstadoTarefa(StrEnum):
    DIRETO = "DIRETO"
    SUBMITTED = "SUBMITTED"
    WORKING = "WORKING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELED = "CANCELED"
    REJECTED = "REJECTED"
    INDISPONIVEL = "INDISPONIVEL"


DIRECT_CATEGORIES = frozenset({Categoria.SUPORTE_GERAL, Categoria.FORA_DE_ESCOPO})
