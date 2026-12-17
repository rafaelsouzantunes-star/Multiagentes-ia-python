"""Fixtures do Especialista Comercial: settings isoladas, catálogo e LLM simulado."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from agents_common.a2a.testing import asgi_client
from agents_common.llm import FakeLLMClient
from commercial_agent.config import CommercialAgentSettings
from commercial_agent.main import create_app

BASE_URL = "http://commercial-agent:8002"
API_KEY = "com-key-test"
CATALOG = "services/commercial_agent/data/catalogo.yaml"


def _resposta(
    no_dominio: bool = True,
    texto: str = "O ERP Nexus tem os planos Essencial (R$ 349,90/mês) e Profissional.",
    pedido_recusado: bool = False,
) -> dict[str, Any]:
    return {
        "no_dominio": no_dominio,
        "resposta": texto,
        "proximos_passos": ["Agende uma demonstração."],
        "confianca": "alta",
        "pedido_recusado": pedido_recusado,
    }


def _make_app(llm: FakeLLMClient | None = None, catalog_path: str = CATALOG) -> FastAPI:
    settings = CommercialAgentSettings(
        _env_file=None,
        OPENAI_APIKEY="sk-test",
        A2A_API_KEY=API_KEY,
        PUBLIC_BASE_URL=BASE_URL,
        catalog_path=catalog_path,
    )
    return create_app(settings, llm=llm or FakeLLMClient(responder=lambda *_: _resposta()))


@pytest.fixture
def resposta() -> Callable[..., dict[str, Any]]:
    """Fábrica do ``ResultadoEspecialista`` devolvido pelo LLM simulado."""
    return _resposta


@pytest.fixture
def make_app() -> Callable[..., FastAPI]:
    """Fábrica da app do commercial-agent (LLM e caminho do catálogo opcionais)."""
    return _make_app


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    async with asgi_client(_make_app(), BASE_URL) as c:
        yield c
