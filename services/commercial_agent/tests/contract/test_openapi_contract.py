"""T073 — contrato REST do commercial-agent contra contracts/specialist.openapi.yaml."""

from pathlib import Path
from typing import Any

import httpx
import pytest
import schemathesis
import yaml
from hypothesis import HealthCheck, settings

from agents_common.llm import FakeLLMClient
from commercial_agent.config import CommercialAgentSettings
from commercial_agent.main import create_app

CONTRACT = Path("specs/001-multiagent-support-a2a/contracts/specialist.openapi.yaml")
CATALOG = "services/commercial_agent/data/catalogo.yaml"
API_KEY = "com-key-test"


def _app() -> Any:
    llm = FakeLLMClient(
        responder=lambda *_: {
            "no_dominio": True,
            "resposta": "Temos os planos Essencial e Profissional.",
            "proximos_passos": ["Agende uma demonstração."],
            "confianca": "alta",
        }
    )
    s = CommercialAgentSettings(
        _env_file=None, OPENAI_APIKEY="sk-test", A2A_API_KEY=API_KEY, catalog_path=CATALOG
    )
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


def test_consulta_schema_matches(contract: dict[str, Any], published: dict[str, Any]) -> None:
    expected = contract["components"]["schemas"]["ConsultaEspecialista"]
    actual = published["components"]["schemas"]["ConsultaEspecialista"]
    assert set(actual["required"]) == set(expected["required"])
    assert set(actual["properties"]) == set(expected["properties"])
    assert actual.get("additionalProperties") is False
    responses = published["paths"]["/v1/consultas"]["post"]["responses"]
    for code in ("200", "401", "422", "503"):
        assert code in responses


async def test_consulta_and_operation_endpoints() -> None:
    transport = httpx.ASGITransport(app=APP)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        body = {"pergunta": "Quais planos vocês oferecem?"}
        assert (await c.post("/v1/consultas", json=body)).status_code == 401
        ok = await c.post("/v1/consultas", json=body, headers={"X-API-Key": API_KEY})
        assert ok.status_code == 200
        assert ok.json()["estado"] == "COMPLETED"
        assert (await c.get("/health")).json()["agente"] == "commercial-agent"
        ready = await c.get("/ready")
        assert ready.status_code == 200
        assert ready.json()["checks"]["catalogo"] == "ok"
