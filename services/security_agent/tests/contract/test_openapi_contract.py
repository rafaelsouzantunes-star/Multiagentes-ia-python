"""T057 — contrato REST do security-agent contra contracts/specialist.openapi.yaml."""

from pathlib import Path
from typing import Any

import httpx
import pytest
import schemathesis
import yaml
from hypothesis import HealthCheck, settings

from agents_common.llm import FakeLLMClient
from security_agent.config import SecurityAgentSettings
from security_agent.main import create_app

CONTRACT = Path("specs/001-multiagent-support-a2a/contracts/specialist.openapi.yaml")
API_KEY = "sec-key-test"


def _app() -> Any:
    llm = FakeLLMClient(
        responder=lambda *_: {
            "no_dominio": True,
            "resposta": "Sim, os dados são criptografados.",
            "proximos_passos": [],
            "confianca": "alta",
        }
    )
    s = SecurityAgentSettings(_env_file=None, OPENAI_APIKEY="sk-test", A2A_API_KEY=API_KEY)
    return create_app(s, llm=llm)


APP = _app()
schema = schemathesis.openapi.from_asgi("/openapi.json", APP)


@schema.include(path_regex=r"^/(v1/consultas|health|ready)$").parametrize()
@settings(max_examples=25, deadline=None, suppress_health_check=list(HealthCheck))
def test_api_conforms_to_published_openapi(case: schemathesis.Case[Any]) -> None:
    case.call_and_validate(headers={"X-API-Key": API_KEY})


@pytest.fixture(scope="module")
def contract() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    return data


@pytest.fixture(scope="module")
def published() -> dict[str, Any]:
    data: dict[str, Any] = APP.openapi()
    return data


def test_rest_paths_match_contract(contract: dict[str, Any], published: dict[str, Any]) -> None:
    for path in ("/v1/consultas", "/health", "/ready"):
        assert path in contract["paths"]
        assert path in published["paths"]
    responses = published["paths"]["/v1/consultas"]["post"]["responses"]
    for code in ("200", "401", "422", "503"):
        assert code in responses


def test_consulta_schema_matches(contract: dict[str, Any], published: dict[str, Any]) -> None:
    expected = contract["components"]["schemas"]["ConsultaEspecialista"]
    actual = published["components"]["schemas"]["ConsultaEspecialista"]
    assert set(actual["required"]) == set(expected["required"])
    assert set(actual["properties"]) == set(expected["properties"])
    assert actual.get("additionalProperties") is False


def test_resultado_schema_matches(contract: dict[str, Any], published: dict[str, Any]) -> None:
    expected = contract["components"]["schemas"]["ResultadoEspecialista"]
    actual = published["components"]["schemas"]["ResultadoEspecialista"]
    assert set(expected["properties"]) == set(actual["properties"])
    assert set(actual["required"]) <= set(expected["required"])


async def test_consulta_requires_api_key() -> None:
    transport = httpx.ASGITransport(app=APP)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        r = await c.post("/v1/consultas", json={"pergunta": "Os dados são criptografados?"})
        assert r.status_code == 401
        ok = await c.post(
            "/v1/consultas",
            json={"pergunta": "Os dados são criptografados?"},
            headers={"X-API-Key": API_KEY},
        )
        assert ok.status_code == 200
        assert ok.json()["estado"] == "COMPLETED"


async def test_health_and_ready() -> None:
    transport = httpx.ASGITransport(app=APP)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        health = (await c.get("/health")).json()
        assert health["status"] == "ok"
        assert health["agente"] == "security-agent"
        assert (await c.get("/ready")).status_code == 200
