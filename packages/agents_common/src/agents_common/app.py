"""Fábrica da app FastAPI base: logging, correlação, erros padronizados e health."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Any

from fastapi import FastAPI

from agents_common.errors import install_exception_handlers
from agents_common.health import HealthRegistry, create_health_router
from agents_common.observability import CorrelationIdMiddleware, configure_logging


def create_base_app(
    *,
    agent_name: str,
    version: str,
    title: str,
    description: str,
    log_level: str = "INFO",
    lifespan: Callable[[FastAPI], AbstractAsyncContextManager[Any]] | None = None,
) -> FastAPI:
    """Cria a app com Swagger em ``/docs``, ``X-Correlation-ID``, ProblemDetails e health.

    O registro de checks de prontidão fica em ``app.state.health``.
    """
    configure_logging(agent_name, log_level)
    app = FastAPI(
        title=title,
        version=version,
        description=description,
        lifespan=lifespan,
        openapi_tags=[
            {"name": "operacao", "description": "Saúde e prontidão"},
        ],
    )
    health = HealthRegistry()
    app.state.health = health
    app.state.agent_name = agent_name
    install_exception_handlers(app)
    app.add_middleware(CorrelationIdMiddleware)
    app.include_router(create_health_router(agent_name, version, health))
    return app
