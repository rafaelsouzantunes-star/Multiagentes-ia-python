"""T031 — derivação de status e montagem da RespostaEstruturada."""

import pytest

from orchestrator.api.schemas import AgenteConsultado
from orchestrator.domain.enums import Categoria, EstadoTarefa, StatusAtendimento
from orchestrator.domain.status import build_response, derive_status, personalize

E = EstadoTarefa
S = StatusAtendimento


@pytest.mark.parametrize(
    ("fallback", "estados", "esperado"),
    [
        (False, [], S.CONCLUIDO),
        (True, [], S.PARCIAL),
        (False, [E.COMPLETED], S.CONCLUIDO),
        (False, [E.COMPLETED, E.COMPLETED], S.CONCLUIDO),
        (False, [E.COMPLETED, E.FAILED], S.PARCIAL),
        (False, [E.COMPLETED, E.INDISPONIVEL], S.PARCIAL),
        (False, [E.COMPLETED, E.CANCELED], S.PARCIAL),
        (False, [E.INDISPONIVEL], S.FALHA),
        (False, [E.FAILED, E.CANCELED], S.FALHA),
        (False, [E.REJECTED], S.CONCLUIDO),
    ],
)
def test_derive_status(
    fallback: bool, estados: list[EstadoTarefa], esperado: StatusAtendimento
) -> None:
    assert derive_status(fallback=fallback, delegated=estados) == esperado


def test_personalize_adds_name_once() -> None:
    assert personalize("Maria", "Use o portal.") == "Olá, Maria! Use o portal."
    assert personalize("Maria", "Olá, Maria! Use o portal.") == "Olá, Maria! Use o portal."
    assert personalize("José Silva", "Olá, Jose! Tudo certo.") == "Olá, Jose! Tudo certo."


def test_build_response_fields() -> None:
    r = build_response(
        nome="Maria",
        pergunta="Oi?",
        correlation_id="0b9c2f5e-8f3d-4a8e-b1a7-7d1e7f6c2a33",
        categoria=Categoria.SUPORTE_GERAL,
        resposta="x" * 9000,
        agentes=[AgenteConsultado(agente="orquestrador", estado=E.DIRETO, duracao_ms=5)],
        status=S.CONCLUIDO,
        proximos_passos=["a", "a", "b", "c", "d", "e", "f", " "],
    )
    assert len(r.resposta) == 8000
    assert r.proximos_passos == ["a", "b", "c", "d", "e"]
    assert r.respondido_em.tzinfo is not None
    assert r.respondido_em.utcoffset().total_seconds() == 0  # type: ignore[union-attr]
    assert r.agentes[0].estado == E.DIRETO
