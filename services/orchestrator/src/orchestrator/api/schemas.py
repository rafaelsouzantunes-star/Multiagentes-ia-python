"""Schemas da API pública do Orquestrador (contracts/orchestrator.openapi.yaml)."""

from __future__ import annotations

import unicodedata
from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from orchestrator.domain.enums import Categoria, EstadoTarefa, StatusAtendimento


def _no_control_chars(allow_newlines: bool) -> Callable[[str], str]:
    allowed = {"\n", "\t", "\r"} if allow_newlines else set()

    def check(value: str) -> str:
        for ch in value:
            if ch not in allowed and unicodedata.category(ch) == "Cc":
                raise ValueError("contém caracteres de controle não permitidos")
        return value

    return check


# Os patterns publicam no OpenAPI as mesmas regras da validação: ao menos um caractere
# visível e nenhum caractere de controle (a pergunta aceita \t, \n e \r).
_NOME_PATTERN = r"^[^\x00-\x1f\x7f-\x9f]*[^\s\x00-\x1f\x7f-\x9f][^\x00-\x1f\x7f-\x9f]*$"
_PERGUNTA_PATTERN = (
    r"^[^\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]*[^\s\x00-\x1f\x7f-\x9f]"
    r"[^\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]*$"
)

Nome = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=_NOME_PATTERN),
    AfterValidator(_no_control_chars(allow_newlines=False)),
]
Pergunta = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=2000, pattern=_PERGUNTA_PATTERN
    ),
    AfterValidator(_no_control_chars(allow_newlines=True)),
]


class SolicitacaoAtendimento(BaseModel):
    """Entrada: nome do usuário e pergunta."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [{"nome": "Maria", "pergunta": "Como redefino minha senha do portal?"}]
        },
    )

    nome: Nome = Field(description="Nome do usuário (1–100 caracteres)")
    pergunta: Pergunta = Field(description="Pergunta do usuário (1–2000 caracteres)")


class AgenteConsultado(BaseModel):
    agente: str = Field(examples=["orquestrador", "security-agent", "commercial-agent"])
    skill_id: str | None = None
    task_id: str | None = None
    estado: EstadoTarefa
    duracao_ms: int = Field(ge=0)


class RespostaEstruturada(BaseModel):
    """Resposta estruturada devolvida para toda requisição válida (FR-003)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "atendimento_id": "6f1c1b0e-2b7a-4d2f-9a51-2f0c3c9e8a10",
                "correlation_id": "0b9c2f5e-8f3d-4a8e-b1a7-7d1e7f6c2a33",
                "nome": "João",
                "pergunta": "Os dados dos meus clientes são criptografados?",
                "categoria": "seguranca_informacao",
                "resposta": (
                    "Olá, João! Sim — os dados são criptografados em trânsito e em repouso."
                ),
                "agentes": [
                    {"agente": "orquestrador", "estado": "DIRETO", "duracao_ms": 1450},
                    {
                        "agente": "security-agent",
                        "skill_id": "protecao-dados",
                        "task_id": "t-91f2",
                        "estado": "COMPLETED",
                        "duracao_ms": 6200,
                    },
                ],
                "status": "concluido",
                "proximos_passos": ["Consulte a política de segurança no portal do cliente."],
                "respondido_em": "2026-12-10T14:03:22Z",
            }
        }
    )

    atendimento_id: str
    correlation_id: str
    nome: str
    pergunta: str
    categoria: Categoria
    resposta: str = Field(min_length=1, max_length=8000)
    agentes: list[AgenteConsultado] = Field(min_length=1)
    status: StatusAtendimento
    proximos_passos: list[str] = Field(max_length=5)
    respondido_em: datetime


class EspecialistaRegistrado(BaseModel):
    nome: str | None
    base_url: str
    versao: str | None = None
    disponibilidade: Literal["disponivel", "indisponivel", "desconhecido"]
    skills: list[str] = Field(default_factory=list)
    ultima_verificacao: datetime | None = None
