"""T046 — contrato do Agent Card do commercial-agent."""

import json
from pathlib import Path

import httpx

from agents_common.a2a import validate_agent_card

REFERENCE = Path("specs/001-multiagent-support-a2a/contracts/commercial-agent.agent-card.json")
REFERENCE_CARD = json.loads(REFERENCE.read_text(encoding="utf-8"))


async def test_card_is_public_valid_and_has_three_skills(client: httpx.AsyncClient) -> None:
    r = await client.get("http://commercial-agent:8002/.well-known/agent-card.json")
    assert r.status_code == 200
    card = r.json()
    validate_agent_card(card)
    assert card["name"] == "commercial-agent"
    reference = REFERENCE_CARD
    assert [s["id"] for s in card["skills"]] == [s["id"] for s in reference["skills"]]
    assert len(card["skills"]) == 3
    assert all(s["description"] and s["examples"] for s in card["skills"])
    interface = card["supportedInterfaces"][0]
    assert interface["protocolBinding"] == "JSONRPC"
    assert interface["protocolVersion"] == "1.0"
    assert interface["url"] == "http://commercial-agent:8002/a2a/v1"
