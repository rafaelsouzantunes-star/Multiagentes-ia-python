"""Fixtures do Especialista em Segurança: settings isoladas e LLM simulado."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from agents_common.a2a.testing import asgi_client
from agents_common.llm import FakeLLMClient
from security_agent.config import SecurityAgentSettings
from security_agent.main import create_app

BASE_URL = "http://security-agent:8001"
API_KEY = "sec-key-test"


def _resposta(
    no_dominio: bool = True,
    texto: str = "Sim. Os dados são criptografados em trânsito (TLS) e em repouso (AES-256).",
    pedido_recusado: bool = False,
) -> dict[str, Any]:
    return {
        "no_dominio": no_dominio,
        "resposta": texto,
        "proximos_passos": ["Consulte a política de segurança no portal do cliente."],
        "confianca": "alta",
        "pedido_recusado": pedido_recusado,
    }


def settings() -> SecurityAgentSettings:
    return SecurityAgentSettings(
        _env_file=None, OPENAI_APIKEY="sk-test", A2A_API_KEY=API_KEY, PUBLIC_BASE_URL=BASE_URL
    )


def _make_app(llm: FakeLLMClient | None = None) -> FastAPI:
    return create_app(settings(), llm=llm or FakeLLMClient(responder=lambda *_: _resposta()))


@pytest.fixture
def resposta() -> Callable[..., dict[str, Any]]:
    """Fábrica do ``ResultadoEspecialista`` devolvido pelo LLM simulado."""
    return _resposta


@pytest.fixture
def make_app() -> Callable[..., FastAPI]:
    """Fábrica da app do security-agent com um ``FakeLLMClient`` opcional."""
    return _make_app


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    async with asgi_client(_make_app(), BASE_URL) as c:
        yield c
