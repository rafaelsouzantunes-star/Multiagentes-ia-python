"""``POST /v1/consultas`` do Especialista em Segurança."""

from __future__ import annotations

from fastapi import APIRouter

from agents_common.a2a.consultas import create_consultas_router

from security_agent.domain.security_service import SecurityService

EXAMPLES = {
    "criptografia": {"pergunta": "Os dados dos meus clientes são criptografados?"},
    "mfa": {"pergunta": "Como ativo a autenticação em dois fatores?"},
    "phishing": {"pergunta": "Recebi um e-mail suspeito em nome da empresa, o que faço?"},
}


def create_router(service: SecurityService, api_key: str) -> APIRouter:
    return create_consultas_router(service, api_key=api_key, examples=EXAMPLES)
