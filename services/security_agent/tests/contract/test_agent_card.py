"""T045 — contrato do Agent Card do security-agent."""

import json
from pathlib import Path
from typing import Any

import httpx

from agents_common.a2a import validate_agent_card

REFERENCE = Path("specs/001-multiagent-support-a2a/contracts/security-agent.agent-card.json")
REFERENCE_CARD = json.loads(REFERENCE.read_text(encoding="utf-8"))


async def _card(client: httpx.AsyncClient) -> dict[str, Any]:
    r = await client.get("http://security-agent:8001/.well-known/agent-card.json")
    assert r.status_code == 200
    data: dict[str, Any] = r.json()
    return data


async def test_card_is_public_and_valid(client: httpx.AsyncClient) -> None:
    # Sem X-API-Key: o card é público.
    card = await _card(client)
    validate_agent_card(card)
    assert card["name"] == "security-agent"


async def test_card_has_four_skills_matching_contract(client: httpx.AsyncClient) -> None:
    card = await _card(client)
    reference = REFERENCE_CARD
    assert [s["id"] for s in card["skills"]] == [s["id"] for s in reference["skills"]]
    assert len(card["skills"]) == 4
    for skill in card["skills"]:
        assert skill["description"]
        assert skill["examples"]


async def test_card_announces_jsonrpc_1_0_and_api_key(client: httpx.AsyncClient) -> None:
    card = await _card(client)
    interface = card["supportedInterfaces"][0]
    assert interface["protocolBinding"] == "JSONRPC"
    assert interface["protocolVersion"] == "1.0"
    assert interface["url"] == "http://security-agent:8001/a2a/v1"
    scheme = card["securitySchemes"]["apiKey"]["apiKeySecurityScheme"]
    assert scheme == {"location": "header", "name": "X-API-Key"}
    assert card["capabilities"].get("streaming", False) is False
