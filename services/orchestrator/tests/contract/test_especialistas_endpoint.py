"""T048 — contrato de ``GET /v1/especialistas`` contra contracts/orchestrator.openapi.yaml."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import jsonschema
import yaml

CONTRACT = Path("specs/001-multiagent-support-a2a/contracts/orchestrator.openapi.yaml")


def _item_schema() -> dict[str, Any]:
    spec = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    op = spec["paths"]["/v1/especialistas"]["get"]
    schema: dict[str, Any] = op["responses"]["200"]["content"]["application/json"]["schema"]
    schema = {**schema, "components": spec["components"]}
    return schema


def _validate(body: Any) -> None:
    schema = _item_schema()
    resolver_root = {"components": schema.pop("components"), **schema}
    jsonschema.validate(body, resolver_root)


async def test_lists_both_specialists_available(build_system: Callable[..., Any]) -> None:
    system = await build_system()
    r = await system.client.get("/v1/especialistas")
    assert r.status_code == 200
    body = r.json()
    _validate(body)
    by_name = {e["nome"]: e for e in body}
    assert set(by_name) == {"security-agent", "commercial-agent"}
    assert all(e["disponibilidade"] == "disponivel" for e in body)
    assert "protecao-dados" in by_name["security-agent"]["skills"]
    assert "planos-precos" in by_name["commercial-agent"]["skills"]


async def test_specialist_down_at_startup_is_unavailable(build_system: Callable[..., Any]) -> None:
    system = await build_system(security=False)
    body = (await system.client.get("/v1/especialistas")).json()
    _validate(body)
    estados = {e["base_url"]: e["disponibilidade"] for e in body}
    assert estados["http://security-agent:8001"] == "indisponivel"
    assert estados["http://commercial-agent:8002"] == "disponivel"
    ready = await system.client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["checks"]["especialistas"] == "degraded"


async def test_before_discovery_state_is_unknown(build_system: Callable[..., Any]) -> None:
    system = await build_system(discover=False)
    body = (await system.client.get("/v1/especialistas")).json()
    _validate(body)
    assert {e["disponibilidade"] for e in body} == {"desconhecido"}
