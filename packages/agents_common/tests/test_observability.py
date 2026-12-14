import json
import uuid

import httpx
import pytest
import structlog

from agents_common.observability import configure_logging, get_logger, redact


async def test_generates_correlation_id_when_absent(client: httpx.AsyncClient) -> None:
    r = await client.get("/health")
    uuid.UUID(r.headers["x-correlation-id"])


async def test_reuses_valid_correlation_id(client: httpx.AsyncClient) -> None:
    cid = str(uuid.uuid4())
    r = await client.get("/health", headers={"X-Correlation-ID": cid})
    assert r.headers["x-correlation-id"] == cid


async def test_replaces_invalid_correlation_id(client: httpx.AsyncClient) -> None:
    r = await client.get("/health", headers={"X-Correlation-ID": "nao-e-uuid"})
    assert r.headers["x-correlation-id"] != "nao-e-uuid"
    uuid.UUID(r.headers["x-correlation-id"])


def test_logs_are_json_with_agent_and_correlation(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("agente-x", "INFO")
    structlog.contextvars.bind_contextvars(correlation_id="abc")
    try:
        get_logger("t").info("evento_teste", api_key="sk-123", valor=1)
    finally:
        structlog.contextvars.unbind_contextvars("correlation_id")
    line = capsys.readouterr().out.strip().splitlines()[-1]
    data = json.loads(line)
    assert data["mensagem"] == "evento_teste"
    assert data["agente"] == "agente-x"
    assert data["correlation_id"] == "abc"
    assert data["level"] == "info"
    assert "timestamp" in data
    assert "sk-123" not in line


def test_redact_hides_text() -> None:
    out = redact("Maria da Silva")
    assert out["tamanho"] == 14
    assert "Maria" not in json.dumps(out)
    assert redact("Maria da Silva") == out
    assert redact(None) == {"tamanho": 0, "hash": ""}
