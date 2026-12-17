"""``GET /v1/especialistas`` — especialistas descobertos via Agent Card."""

from __future__ import annotations

from fastapi import APIRouter, Request

from orchestrator.a2a.registry import SpecialistRegistry
from orchestrator.api.schemas import EspecialistaRegistrado


def create_especialistas_router() -> APIRouter:
    router = APIRouter(prefix="/v1", tags=["operacao"])

    @router.get(
        "/especialistas",
        response_model=list[EspecialistaRegistrado],
        summary="Especialistas descobertos via Agent Card e sua disponibilidade",
        operation_id="listarEspecialistas",
    )
    async def listar(request: Request) -> list[EspecialistaRegistrado]:
        registry: SpecialistRegistry | None = getattr(request.app.state, "registry", None)
        if registry is None:
            return []
        return [
            EspecialistaRegistrado(
                nome=e.name,
                base_url=e.base_url,
                versao=e.card.version if e.card else None,
                disponibilidade=e.estado,
                skills=e.skill_ids,
                ultima_verificacao=e.ultima_verificacao,
            )
            for e in registry.entries()
        ]

    return router
