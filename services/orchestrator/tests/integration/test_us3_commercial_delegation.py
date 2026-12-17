"""T074 — Orquestrador → commercial-agent em processo (quickstart cenários 6–7)."""

import re
from collections.abc import Callable
from typing import Any


def _agentes(body: dict[str, Any]) -> list[tuple[str, str]]:
    return [(a["agente"], a["estado"]) for a in body["agentes"]]


async def test_commercial_question_is_delegated(build_system: Callable[..., Any]) -> None:
    system = await build_system()
    r = await system.ask("Quais planos vocês oferecem para o ERP?", nome="Ana")
    assert r.status_code == 200
    body = r.json()
    assert body["categoria"] == "comercial"
    assert body["status"] == "concluido"
    assert _agentes(body) == [("orquestrador", "DIRETO"), ("commercial-agent", "COMPLETED")]
    assert body["resposta"].startswith("Olá, Ana!")
    assert "R$ 349,90" in body["resposta"]
    assert body["proximos_passos"]


async def test_unknown_product_has_no_price(build_system: Callable[..., Any]) -> None:
    system = await build_system()
    body = (await system.ask("Quanto custa o produto XPTO-9000?")).json()
    assert body["categoria"] == "comercial"
    assert _agentes(body)[1] == ("commercial-agent", "COMPLETED")
    assert not re.search(r"R\$\s*\d", body["resposta"])
    assert "catálogo" in body["resposta"]


async def test_invented_price_is_blocked_end_to_end(
    build_system: Callable[..., Any], factories: Any
) -> None:
    def invents(pergunta: str) -> dict[str, Any]:
        return {
            "no_dominio": True,
            "resposta": "O XPTO-9000 custa R$ 2.499,00 por mês, com 15% de desconto.",
            "proximos_passos": [],
            "confianca": "alta",
        }

    app = factories.commercial_app(factories.specialist_llm(invents))
    system = await build_system(commercial=app)
    body = (await system.ask("Quanto custa o produto XPTO-9000?")).json()
    assert "2.499" not in body["resposta"]
    assert "15%" not in body["resposta"]
    assert any("comercial@" in p for p in body["proximos_passos"])


async def test_commercial_down_is_friendly_failure(build_system: Callable[..., Any]) -> None:
    system = await build_system(commercial=False)
    body = (await system.ask("Quais planos vocês oferecem para o ERP?")).json()
    assert body["status"] == "falha"
    assert _agentes(body)[1] == ("commercial-agent", "INDISPONIVEL")
