"""T100 — auditoria de logs (FR-029, SC-010): sem dados pessoais nem segredos; sempre com ID."""

import json
import uuid
from collections.abc import Callable
from typing import Any

import pytest

NOME = "Zuleica Brandemburgo"
PERGUNTAS = [
    "Como redefino minha senha do portal Xylofone?",  # suporte geral
    "Os dados dos meus clientes Xylofone são criptografados?",  # segurança
    "Quais planos vocês oferecem para o ERP Xylofone?",  # comercial
    "O plano Enterprise Xylofone inclui certificação ISO 27001?",  # múltipla
]
SEGREDOS = ["sk-test", "sec-key-test", "com-key-test"]


async def test_logs_never_contain_name_question_or_keys(
    build_system: Callable[..., Any], capsys: pytest.CaptureFixture[str]
) -> None:
    system = await build_system(security=False)  # inclui caminhos de falha
    system_ok = await build_system()
    capsys.readouterr()

    ids: list[str] = []
    for sistema in (system, system_ok):
        for pergunta in PERGUNTAS:
            cid = str(uuid.uuid4())
            ids.append(cid)
            r = await sistema.ask(pergunta, nome=NOME, headers={"X-Correlation-ID": cid})
            assert r.status_code == 200

    out = capsys.readouterr().out
    assert out, "nenhum log foi emitido"
    for proibido in [NOME, "Zuleica", "Xylofone", *SEGREDOS, *PERGUNTAS]:
        assert proibido not in out, f"log contém {proibido!r}"

    events = [json.loads(line) for line in out.splitlines() if line.startswith("{")]
    concluidos = [e for e in events if e.get("mensagem") == "atendimento_concluido"]
    assert len(concluidos) == len(ids)
    assert [e["correlation_id"] for e in concluidos] == ids
    for event in concluidos:
        assert set(event["nome"]) == {"tamanho", "hash"}
        assert set(event["pergunta"]) == {"tamanho", "hash"}
        for campo in ("categoria", "status", "agentes", "latencia_ms", "tokens_entrada"):
            assert campo in event
    for event in events:
        if event.get("mensagem") in {"delegacao", "a2a_tarefa", "roteamento_decidido"}:
            assert event.get("correlation_id") in ids


async def test_invalid_input_is_not_logged(
    build_system: Callable[..., Any], capsys: pytest.CaptureFixture[str]
) -> None:
    system = await build_system(discover=False)
    capsys.readouterr()
    r = await system.client.post(
        "/v1/atendimentos", json={"nome": NOME, "pergunta": "x" * 2001 + "Xylofone"}
    )
    assert r.status_code == 422
    out = capsys.readouterr().out
    assert NOME not in out
    assert "Xylofone" not in out
    assert "Xylofone" not in r.text
