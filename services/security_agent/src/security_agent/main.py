"""Composição da app do Especialista em Segurança.

Execução: ``uvicorn security_agent.main:create_app --factory --port 8001``.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI

from agents_common.a2a.specialist import mount_a2a
from agents_common.app import create_base_app
from agents_common.llm import LLMClient
from agents_common.llm.openai_client import OpenAIClient

from security_agent.a2a.card import build_card
from security_agent.a2a.executor import SecurityExecutor
from security_agent.api.routes_consultas import create_router
from security_agent.config import AGENT_NAME, VERSION, SecurityAgentSettings
from security_agent.domain.security_service import SecurityService

DESCRIPTION = """
Especialista em **Segurança da Informação** do atendimento multiagente.

- Canal agente-a-agente: **A2A v1.0** (JSON-RPC) em `POST /a2a/v1`, anunciado no Agent Card
  `/.well-known/agent-card.json`. Requer `X-API-Key` e `A2A-Version: 1.0`.
- `POST /v1/consultas`: mesma lógica, para operação e testes manuais via Swagger.
"""


def create_app(
    settings: SecurityAgentSettings | None = None, *, llm: LLMClient | None = None
) -> FastAPI:
    settings = settings or SecurityAgentSettings()  # type: ignore[call-arg]
    llm_client: LLMClient = llm or OpenAIClient(settings)
    service = SecurityService(llm_client)
    api_key = settings.a2a_api_key.get_secret_value()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            if llm is None and isinstance(llm_client, OpenAIClient):
                await llm_client.aclose()

    app = create_base_app(
        agent_name=AGENT_NAME,
        version=VERSION,
        title="Especialista em Segurança da Informação — API",
        description=DESCRIPTION,
        log_level=settings.log_level,
        lifespan=lifespan,
    )

    async def config_check() -> Literal["ok", "fail"]:
        return "ok" if api_key.strip() else "fail"

    app.state.health.register("configuracao", config_check)
    app.include_router(create_router(service, api_key))
    mount_a2a(
        app,
        card=build_card(settings.public_base_url),
        executor=SecurityExecutor(service),
        api_key=api_key,
    )
    return app
