"""T047 — SpecialistRegistry: descoberta, validação, estados e refresh (com respx)."""

import asyncio
from typing import Any

import httpx
import pytest
import respx

from agents_common.a2a import card_to_dict
from commercial_agent.a2a.card import build_card as commercial_card
from orchestrator.a2a.registry import SpecialistRegistry
from orchestrator.config import OrchestratorSettings
from security_agent.a2a.card import build_card as security_card

SEC = "http://security-agent:8001"
COM = "http://commercial-agent:8002"
CARD_PATH = "/.well-known/agent-card.json"


def _sec_card() -> dict[str, Any]:
    return card_to_dict(security_card(SEC))


def _com_card() -> dict[str, Any]:
    return card_to_dict(commercial_card(COM))


@pytest.fixture
async def http() -> Any:
    async with httpx.AsyncClient() as client:
        yield client


@respx.mock
async def test_discovery_ok_builds_summaries(http: httpx.AsyncClient) -> None:
    respx.get(SEC + CARD_PATH).respond(json=_sec_card())
    respx.get(COM + CARD_PATH).respond(json=_com_card())
    registry = SpecialistRegistry([SEC, COM], http)
    await registry.discover_all()

    assert [e.estado for e in registry.entries()] == ["disponivel", "disponivel"]
    assert registry.find("security-agent") is not None
    assert registry.get_available("commercial-agent") is not None
    resumos = {r.nome: r for r in registry.summaries()}
    assert set(resumos) == {"security-agent", "commercial-agent"}
    assert len(resumos["security-agent"].skills) == 4
    assert resumos["security-agent"].skills[0].exemplos
    assert await registry.health_check() == "ok"


@respx.mock
async def test_invalid_card_marks_unavailable(http: httpx.AsyncClient) -> None:
    card = _sec_card()
    del card["supportedInterfaces"]
    respx.get(SEC + CARD_PATH).respond(json=card)
    registry = SpecialistRegistry([SEC], http)
    await registry.discover_all()
    entry = registry.entries()[0]
    assert entry.estado == "indisponivel"
    assert entry.card is None
    assert entry.ultima_verificacao is not None
    assert registry.summaries() == []
    assert await registry.health_check() == "degraded"


@respx.mock
async def test_non_json_and_http_errors_mark_unavailable(http: httpx.AsyncClient) -> None:
    respx.get(SEC + CARD_PATH).respond(text="<html>")
    respx.get(COM + CARD_PATH).respond(status_code=500)
    registry = SpecialistRegistry([SEC, COM], http)
    await registry.discover_all()
    assert {e.estado for e in registry.entries()} == {"indisponivel"}


@respx.mock
async def test_timeout_marks_unavailable(http: httpx.AsyncClient) -> None:
    respx.get(SEC + CARD_PATH).mock(side_effect=httpx.ConnectTimeout("timeout"))
    registry = SpecialistRegistry([SEC], http, timeout_seconds=0.1)
    await registry.discover_all()
    assert registry.entries()[0].estado == "indisponivel"


@respx.mock
async def test_state_transitions_and_refresh_of_unavailable(http: httpx.AsyncClient) -> None:
    route = respx.get(SEC + CARD_PATH)
    route.side_effect = [httpx.ConnectError("down"), httpx.Response(200, json=_sec_card())]
    registry = SpecialistRegistry([SEC], http)
    assert registry.entries()[0].estado == "desconhecido"
    await registry.discover_all()
    assert registry.entries()[0].estado == "indisponivel"
    await registry.refresh_unavailable()
    assert registry.entries()[0].estado == "disponivel"
    # disponível não é rebuscado no refresh
    await registry.refresh_unavailable()
    assert route.call_count == 2
    registry.mark_unavailable("security-agent")
    assert registry.get_available("security-agent") is None


@respx.mock
async def test_background_refresh_rediscovers(http: httpx.AsyncClient) -> None:
    route = respx.get(SEC + CARD_PATH)
    route.side_effect = [httpx.ConnectError("down"), httpx.Response(200, json=_sec_card())]
    registry = SpecialistRegistry([SEC], http, refresh_seconds=0.05)
    registry.start()
    try:
        for _ in range(100):
            if registry.entries()[0].estado == "disponivel":
                break
            await asyncio.sleep(0.02)
    finally:
        await registry.stop()
    assert registry.entries()[0].estado == "disponivel"


def test_api_key_is_mapped_by_card_name() -> None:
    settings = OrchestratorSettings(
        _env_file=None,
        OPENAI_APIKEY="sk-test",
        security_agent_api_key="sec",
        commercial_agent_api_key="com",
    )
    assert settings.api_key_for(_sec_card()["name"]) == "sec"
    assert settings.api_key_for(_com_card()["name"]) == "com"
    assert settings.api_key_for("desconhecido") is None
