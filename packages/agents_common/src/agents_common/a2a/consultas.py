"""Endpoint REST ``POST /v1/consultas`` dos especialistas (mesmo serviço do executor A2A)."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Security
from pydantic import BaseModel

from agents_common.a2a.auth import api_key_scheme, require_api_key
from agents_common.a2a.messages import ConsultaEspecialista, ResultadoEspecialista
from agents_common.a2a.specialist import SpecialistService, run_specialist
from agents_common.errors import PROBLEM_RESPONSES
from agents_common.observability.logging import get_logger
from agents_common.observability.redaction import redact

logger = get_logger(__name__)


class RespostaConsulta(BaseModel):
    task_id: str
    estado: Literal["COMPLETED", "REJECTED", "FAILED"]
    resultado: ResultadoEspecialista | None


def create_consultas_router(
    service: SpecialistService, *, api_key: str | None, examples: dict[str, dict[str, str]]
) -> APIRouter:
    router = APIRouter(prefix="/v1", tags=["consulta"])

    @router.post(
        "/consultas",
        response_model=RespostaConsulta,
        summary="Consulta direta ao especialista (operação/testes)",
        operation_id="consultarEspecialista",
        dependencies=[Security(api_key_scheme), Depends(require_api_key(api_key))],
        responses={k: v for k, v in PROBLEM_RESPONSES.items() if k in (401, 422, 503)},
        openapi_extra={
            "requestBody": {
                "content": {
                    "application/json": {"examples": {k: {"value": v} for k, v in examples.items()}}
                }
            }
        },
    )
    async def consultar(consulta: ConsultaEspecialista) -> RespostaConsulta:
        outcome = await run_specialist(service, consulta)
        task_id = str(uuid.uuid4())
        estado = outcome.estado_nome
        logger.info(
            "consulta_rest",
            task_id=task_id,
            estado=estado,
            skill_id=outcome.skill_id,
            pergunta=redact(consulta.pergunta),
        )
        return RespostaConsulta(
            task_id=task_id,
            estado=estado,
            resultado=outcome.resultado,
        )

    return router
