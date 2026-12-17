"""T028 — contrato REST do Orquestrador: schemathesis + comparação com o OpenAPI do contrato."""

from pathlib import Path
from typing import Any

import pytest
import schemathesis
import yaml
from hypothesis import HealthCheck, settings

from agents_common.llm import FakeLLMClient
from orchestrator.config import OrchestratorSettings
from orchestrator.main import create_app

CONTRACT = Path("specs/001-multiagent-support-a2a/contracts/orchestrator.openapi.yaml")


def _app() -> Any:
    fake = FakeLLMClient(
        responder=lambda *_: {
            "categoria": "suporte_geral",
            "especialistas": [],
            "resposta_direta": "Olá! Use o portal do cliente.",
            "justificativa": "t",
        }
    )
    settings_ = OrchestratorSettings(
        _env_file=None, OPENAI_APIKEY="sk-test", specialist_urls="http://127.0.0.1:9"
    )
    return create_app(settings_, llm=fake, start_registry=False)


APP = _app()
schema = schemathesis.openapi.from_asgi("/openapi.json", APP)


@schema.include(path_regex=r"^/(v1/atendimentos|v1/especialistas|health|ready)$").parametrize()
@settings(max_examples=25, deadline=None, suppress_health_check=list(HealthCheck))
def test_api_conforms_to_published_openapi(case: schemathesis.Case[Any]) -> None:
    case.call_and_validate()


@pytest.fixture(scope="module")
def contract() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    return data


@pytest.fixture(scope="module")
def published() -> dict[str, Any]:
    data: dict[str, Any] = APP.openapi()
    return data


def _resolve(spec: dict[str, Any], node: dict[str, Any]) -> dict[str, Any]:
    while "$ref" in node:
        name = node["$ref"].split("/")[-1]
        node = spec["components"]["schemas"][name]
    return node


def test_paths_and_methods_match_contract(
    contract: dict[str, Any], published: dict[str, Any]
) -> None:
    for path, ops in contract["paths"].items():
        assert path in published["paths"], path
        for method in ops:
            assert method in published["paths"][path], (path, method)


@pytest.mark.parametrize("code", ["200", "401", "422", "429", "500", "503"])
def test_atendimento_declares_responses(published: dict[str, Any], code: str) -> None:
    assert code in published["paths"]["/v1/atendimentos"]["post"]["responses"]


def test_request_schema_matches(contract: dict[str, Any], published: dict[str, Any]) -> None:
    expected = contract["components"]["schemas"]["SolicitacaoAtendimento"]
    actual = published["components"]["schemas"]["SolicitacaoAtendimento"]
    assert set(actual["required"]) == set(expected["required"])
    assert actual.get("additionalProperties") is False
    for field in ("nome", "pergunta"):
        assert (
            actual["properties"][field]["minLength"] == expected["properties"][field]["minLength"]
        )
        assert (
            actual["properties"][field]["maxLength"] == expected["properties"][field]["maxLength"]
        )


def test_response_schema_matches(contract: dict[str, Any], published: dict[str, Any]) -> None:
    expected = contract["components"]["schemas"]["RespostaEstruturada"]
    actual = published["components"]["schemas"]["RespostaEstruturada"]
    assert set(actual["required"]) == set(expected["required"])
    for enum_name, field in (("Categoria", "categoria"), ("StatusAtendimento", "status")):
        enum = _resolve(published, actual["properties"][field])["enum"]
        assert set(enum) == set(contract["components"]["schemas"][enum_name]["enum"])
    agente = published["components"]["schemas"]["AgenteConsultado"]
    estados = _resolve(published, agente["properties"]["estado"])["enum"]
    assert set(estados) == set(contract["components"]["schemas"]["EstadoAgente"]["enum"])


def test_problem_details_schema_matches(
    contract: dict[str, Any], published: dict[str, Any]
) -> None:
    expected = contract["components"]["schemas"]["ProblemDetails"]
    actual = published["components"]["schemas"]["ProblemDetails"]
    assert set(expected["required"]) <= set(actual["required"])
    assert set(expected["properties"]) <= set(actual["properties"])


def test_swagger_ui_available() -> None:
    from starlette.testclient import TestClient

    with TestClient(APP) as client:
        assert client.get("/docs").status_code == 200
        assert client.get("/openapi.json").status_code == 200
