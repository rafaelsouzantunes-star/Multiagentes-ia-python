"""``POST /v1/atendimentos`` — ponto de entrada único do atendimento."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Request, Security

from agents_common.a2a.auth import api_key_scheme, require_api_key
from agents_common.errors import PROBLEM_RESPONSES, UpstreamUnavailableError
from agents_common.llm import LLMUnavailableError
from agents_common.observability.correlation import CORRELATION_HEADER, get_correlation_id
from orchestrator.api.schemas import RespostaEstruturada, SolicitacaoAtendimento
from orchestrator.domain.atendimento_service import AtendimentoService

EXAMPLES = {
    "suporte": {
        "summary": "Suporte geral",
        "value": {"nome": "Maria", "pergunta": "Como redefino minha senha do portal?"},
    },
    "seguranca": {
        "summary": "Segurança da informação",
        "value": {"nome": "João", "pergunta": "Os dados dos meus clientes são criptografados?"},
    },
    "comercial": {
        "summary": "Comercial",
        "value": {"nome": "Ana", "pergunta": "Quais planos vocês oferecem para o ERP?"},
    },
    "multipla": {
        "summary": "Múltiplos domínios",
        "value": {
            "nome": "Carlos",
            "pergunta": "O plano Enterprise inclui certificação ISO 27001?",
        },
    },
}


def create_atendimento_router(api_key: str | None) -> APIRouter:
    router = APIRouter(prefix="/v1", tags=["atendimento"])
    # Só anuncia o esquema de segurança no OpenAPI quando a chave está configurada.
    auth_dependencies = [Depends(require_api_key(api_key))]
    if api_key:
        auth_dependencies.insert(0, Security(api_key_scheme))

    @router.post(
        "/atendimentos",
        response_model=RespostaEstruturada,
        summary="Envia uma pergunta e recebe a resposta estruturada",
        description=(
            "Falhas de especialistas **não** geram erro HTTP: aparecem em `status` "
            "(`parcial`/`falha`) e em `agentes[].estado`. Autenticação por `X-API-Key` "
            "apenas se `ORCHESTRATOR_API_KEY` estiver definido."
        ),
        operation_id="criarAtendimento",
        dependencies=auth_dependencies,
        responses={
            200: {
                "headers": {CORRELATION_HEADER: {"schema": {"type": "string", "format": "uuid"}}}
            },
            **PROBLEM_RESPONSES,
        },
        openapi_extra={"requestBody": {"content": {"application/json": {"examples": EXAMPLES}}}},
    )
    async def criar_atendimento(
        solicitacao: SolicitacaoAtendimento,
        request: Request,
        x_correlation_id: str | None = Header(
            default=None,
            alias=CORRELATION_HEADER,
            description="UUID para rastrear o atendimento (gerado se ausente/inválido)",
        ),
    ) -> RespostaEstruturada:
        service: AtendimentoService = request.app.state.atendimento_service
        try:
            return await service.atender(solicitacao, get_correlation_id())
        except LLMUnavailableError as exc:
            raise UpstreamUnavailableError() from exc

    return router
