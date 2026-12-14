"""Rotas reutilizáveis de saúde (``/health``) e prontidão (``/ready``)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Literal

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

CheckResult = Literal["ok", "degraded", "fail"]
Check = Callable[[], Awaitable[CheckResult]]


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    agente: str
    versao: str


class Readiness(BaseModel):
    status: Literal["ready", "not_ready"]
    checks: dict[str, CheckResult]


class HealthRegistry:
    """Registro de checks de prontidão. ``fail`` derruba o ready; ``degraded`` não."""

    def __init__(self) -> None:
        self._checks: dict[str, Check] = {}

    def register(self, name: str, check: Check) -> None:
        self._checks[name] = check

    async def run(self) -> Readiness:
        results: dict[str, CheckResult] = {}
        for name, check in self._checks.items():
            try:
                results[name] = await check()
            except Exception:
                results[name] = "fail"
        ready = all(result != "fail" for result in results.values())
        return Readiness(status="ready" if ready else "not_ready", checks=results)


def create_health_router(agent_name: str, version: str, registry: HealthRegistry) -> APIRouter:
    router = APIRouter(tags=["operacao"])

    @router.get("/health", response_model=Health, summary="Liveness", operation_id="health")
    async def health() -> Health:
        return Health(agente=agent_name, versao=version)

    @router.get(
        "/ready",
        response_model=Readiness,
        summary="Readiness",
        operation_id="ready",
        responses={503: {"model": Readiness, "description": "Não pronto"}},
    )
    async def ready() -> JSONResponse:
        readiness = await registry.run()
        status_code = 200 if readiness.status == "ready" else 503
        return JSONResponse(status_code=status_code, content=readiness.model_dump())

    return router
