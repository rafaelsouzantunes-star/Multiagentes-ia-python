"""Composição da app do Especialista Comercial.

Execução: ``uvicorn commercial_agent.main:create_app --factory --port 8002``.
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
from agents_common.observability.logging import get_logger

from commercial_agent.a2a.card import build_card
from commercial_agent.a2a.executor import CommercialExecutor
from commercial_agent.api.routes_consultas import create_router
from commercial_agent.config import AGENT_NAME, VERSION, CommercialAgentSettings
from commercial_agent.domain.catalog import CatalogError, CatalogoComercial, load_catalog
from commercial_agent.domain.commercial_service import CommercialService

logger = get_logger(__name__)

DESCRIPTION = """
Especialista **Comercial** do atendimento multiagente. Responde sobre produtos, planos,
preços e contratação usando **exclusivamente** o catálogo comercial oficial (`CATALOG_PATH`).

- Canal agente-a-agente: **A2A v1.0** (JSON-RPC) em `POST /a2a/v1`, anunciado no Agent Card
  `/.well-known/agent-card.json`. Requer `X-API-Key` e `A2A-Version: 1.0`.
- `POST /v1/consultas`: mesma lógica, para operação e testes manuais via Swagger.
"""


def create_app(
    settings: CommercialAgentSettings | None = None, *, llm: LLMClient | None = None
) -> FastAPI:
    settings = settings or CommercialAgentSettings()  # type: ignore[call-arg]
    llm_client: LLMClient = llm or OpenAIClient(settings)
    api_key = settings.a2a_api_key.get_secret_value()

    catalog: CatalogoComercial | None
    try:
        catalog = load_catalog(settings.catalog_path)
    except CatalogError as exc:
        catalog = None
        error = str(exc)
    service = CommercialService(llm_client, catalog)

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
        title="Especialista Comercial — API",
        description=DESCRIPTION,
        log_level=settings.log_level,
        lifespan=lifespan,
    )
    if catalog is None:
        logger.error("catalogo_invalido", detalhe=error[:300])

    async def catalog_check() -> Literal["ok", "fail"]:
        return "ok" if service.catalog is not None else "fail"

    async def config_check() -> Literal["ok", "fail"]:
        return "ok" if api_key.strip() else "fail"

    app.state.health.register("configuracao", config_check)
    app.state.health.register("catalogo", catalog_check)
    app.include_router(create_router(service, api_key))
    mount_a2a(
        app,
        card=build_card(settings.public_base_url),
        executor=CommercialExecutor(service),
        api_key=api_key,
    )
    return app
