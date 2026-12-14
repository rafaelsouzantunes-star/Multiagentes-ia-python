"""Composição da app do Orquestrador.

Execução: ``uvicorn orchestrator.main:create_app --factory --port 8000``.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

import httpx
from fastapi import FastAPI

from agents_common.a2a import A2A_VERSION, A2A_VERSION_HEADER
from agents_common.a2a.specialist import mount_a2a
from agents_common.app import create_base_app
from agents_common.llm import LLMClient
from agents_common.llm.openai_client import OpenAIClient

from orchestrator.a2a.client import A2ASpecialistGateway
from orchestrator.a2a.registry import SpecialistRegistry
from orchestrator.a2a.server import OrchestratorExecutor, build_orchestrator_card
from orchestrator.api.routes_atendimento import create_atendimento_router
from orchestrator.api.routes_especialistas import create_especialistas_router
from orchestrator.config import AGENT_NAME, VERSION, OrchestratorSettings
from orchestrator.domain.atendimento_service import AtendimentoService
from orchestrator.domain.consolidation import LLMConsolidator
from orchestrator.domain.gateway import SpecialistGateway
from orchestrator.domain.routing import Router

DESCRIPTION = """
Ponto de entrada único do **atendimento multiagente**. Recebe o nome do usuário e a pergunta,
responde dúvidas gerais e suporte de TI ou delega via **A2A v1.0** aos especialistas de
**Segurança da Informação** e **Comercial**, e retorna uma resposta estruturada.

- Toda resposta traz o cabeçalho `X-Correlation-ID` (envie o seu para rastrear).
- Erros seguem `application/problem+json` (RFC 9457).
- O Agent Card do Orquestrador fica em `/.well-known/agent-card.json` e o endpoint A2A
  JSON-RPC em `/a2a/v1`.
"""


def create_app(
    settings: OrchestratorSettings | None = None,
    *,
    llm: LLMClient | None = None,
    gateway: SpecialistGateway | None = None,
    http_client: httpx.AsyncClient | None = None,
    start_registry: bool = True,
) -> FastAPI:
    """Monta a app. Dependências podem ser injetadas (testes)."""
    settings = settings or OrchestratorSettings()  # type: ignore[call-arg]
    llm_client: LLMClient = llm or OpenAIClient(settings)
    http = http_client or httpx.AsyncClient(headers={A2A_VERSION_HEADER: A2A_VERSION})

    registry: SpecialistRegistry | None = None
    if gateway is None:
        registry = SpecialistRegistry(
            settings.specialist_url_list,
            http,
            timeout_seconds=min(settings.a2a_timeout_seconds, 5.0),
            refresh_seconds=settings.agent_card_refresh_seconds,
        )
        gateway = A2ASpecialistGateway(
            registry,
            http,
            api_key_for=settings.api_key_for,
            timeout_seconds=settings.a2a_timeout_seconds,
            max_retries=settings.a2a_max_retries,
        )

    service = AtendimentoService(
        router=Router(llm_client),
        gateway=gateway,
        request_deadline_seconds=settings.request_deadline_seconds,
        consolidator=LLMConsolidator(llm_client),
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if registry is not None and start_registry:
            registry.start()
        try:
            yield
        finally:
            if registry is not None:
                await registry.stop()
            if http_client is None:
                await http.aclose()
            if llm is None and isinstance(llm_client, OpenAIClient):
                await llm_client.aclose()

    app = create_base_app(
        agent_name=AGENT_NAME,
        version=VERSION,
        title="Orquestrador de Atendimento — API",
        description=DESCRIPTION,
        log_level=settings.log_level,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.atendimento_service = service
    app.state.registry = registry

    async def config_check() -> Literal["ok"]:
        return "ok"  # settings já validadas na criação (OPENAI_APIKEY obrigatória)

    app.state.health.register("configuracao", config_check)
    if registry is not None:
        app.state.health.register("especialistas", registry.health_check)

    app.include_router(create_atendimento_router(settings.orchestrator_key))
    app.include_router(create_especialistas_router())
    mount_a2a(
        app,
        card=build_orchestrator_card(settings.public_base_url),
        executor=OrchestratorExecutor(service),
        api_key=settings.orchestrator_key,
    )
    return app
