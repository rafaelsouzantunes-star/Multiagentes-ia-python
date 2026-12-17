"""Derivação de status e montagem da resposta (data-model.md, "Derivação de status")."""

from __future__ import annotations

import unicodedata
import uuid
from collections.abc import Iterable
from datetime import UTC, datetime

from orchestrator.api.schemas import AgenteConsultado, RespostaEstruturada
from orchestrator.domain.enums import Categoria, EstadoTarefa, StatusAtendimento

ORCHESTRATOR_AGENT = "orquestrador"
MAX_RESPOSTA = 8000
MAX_PASSOS = 5

USEFUL_STATES = frozenset({EstadoTarefa.COMPLETED, EstadoTarefa.REJECTED})
FAILED_STATES = frozenset(
    {
        EstadoTarefa.FAILED,
        EstadoTarefa.CANCELED,
        EstadoTarefa.INDISPONIVEL,
        EstadoTarefa.SUBMITTED,
        EstadoTarefa.WORKING,
    }
)


def derive_status(*, fallback: bool, delegated: Iterable[EstadoTarefa]) -> StatusAtendimento:
    """Regras:

    - ``concluido``: resposta direta, ou todas as tarefas úteis (COMPLETED; REJECTED tratado
      pelo Orquestrador como recusa ou resposta direta).
    - ``parcial``: alguma tarefa útil e alguma falha; ou fallback de roteamento.
    - ``falha``: nenhuma tarefa útil.
    """
    estados = list(delegated)
    if not estados:
        return StatusAtendimento.PARCIAL if fallback else StatusAtendimento.CONCLUIDO
    useful = any(e in USEFUL_STATES for e in estados)
    failed = any(e in FAILED_STATES for e in estados)
    if useful and failed:
        return StatusAtendimento.PARCIAL
    if useful:
        return StatusAtendimento.PARCIAL if fallback else StatusAtendimento.CONCLUIDO
    return StatusAtendimento.FALHA


def _fold(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text.casefold())
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def personalize(nome: str, texto: str) -> str:
    """Garante que a resposta cite o nome do usuário (FR-005)."""
    texto = texto.strip()
    primeiro_nome = nome.split()[0] if nome.split() else nome
    if _fold(primeiro_nome) in _fold(texto[:200]):
        return texto
    return f"Olá, {nome}! {texto}"


def build_response(
    *,
    nome: str,
    pergunta: str,
    correlation_id: str,
    categoria: Categoria,
    resposta: str,
    agentes: list[AgenteConsultado],
    status: StatusAtendimento,
    proximos_passos: list[str],
) -> RespostaEstruturada:
    resposta = resposta.strip() or "Não foi possível gerar uma resposta agora."
    if len(resposta) > MAX_RESPOSTA:
        resposta = resposta[: MAX_RESPOSTA - 1].rstrip() + "…"
    passos = [p.strip() for p in proximos_passos if p and p.strip()]
    passos = list(dict.fromkeys(passos))[:MAX_PASSOS]
    return RespostaEstruturada(
        atendimento_id=str(uuid.uuid4()),
        correlation_id=correlation_id,
        nome=nome,
        pergunta=pergunta,
        categoria=categoria,
        resposta=resposta,
        agentes=agentes,
        status=status,
        proximos_passos=passos,
        respondido_em=datetime.now(UTC).replace(microsecond=0),
    )
