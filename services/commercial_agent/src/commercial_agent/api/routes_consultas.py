"""``POST /v1/consultas`` do Especialista Comercial."""

from __future__ import annotations

from fastapi import APIRouter

from agents_common.a2a.consultas import create_consultas_router

from commercial_agent.domain.commercial_service import CommercialService

EXAMPLES = {
    "planos": {"pergunta": "Quais planos vocês oferecem para o ERP?"},
    "demonstracao": {"pergunta": "Como faço para contratar uma demonstração?"},
    "produto_inexistente": {"pergunta": "Quanto custa o produto XPTO-9000?"},
}


def create_router(service: CommercialService, api_key: str) -> APIRouter:
    return create_consultas_router(service, api_key=api_key, examples=EXAMPLES)
