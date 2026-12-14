"""Autenticação A2A por ``X-API-Key`` (declarada no Agent Card) e constantes do protocolo."""

from __future__ import annotations

import hmac
from collections.abc import Awaitable, Callable

from fastapi import Request
from fastapi.security import APIKeyHeader
from starlette.requests import Request as StarletteRequest
from starlette.types import ASGIApp, Receive, Scope, Send

from agents_common.errors import UnauthorizedError, problem_response

A2A_VERSION = "1.0"
A2A_VERSION_HEADER = "A2A-Version"
API_KEY_HEADER = "X-API-Key"
A2A_RPC_PATH = "/a2a/v1"
AGENT_CARD_PATH = "/.well-known/agent-card.json"

api_key_scheme = APIKeyHeader(name=API_KEY_HEADER, auto_error=False, scheme_name="ApiKeyAuth")


def api_key_matches(provided: str | None, expected: str) -> bool:
    """Comparação em tempo constante."""
    if not provided or not expected:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def require_api_key(expected: str | None) -> Callable[[Request], Awaitable[None]]:
    """Dependência FastAPI. Com ``expected`` vazio, a autenticação fica desligada."""

    async def dependency(request: Request) -> None:
        if not expected:
            return
        if not api_key_matches(request.headers.get(API_KEY_HEADER), expected):
            raise UnauthorizedError()

    return dependency


class ApiKeyMiddleware:
    """Exige ``X-API-Key`` nas rotas sob ``path_prefix`` (usado no endpoint JSON-RPC A2A).

    O endpoint do SDK é montado como rota Starlette, fora do sistema de dependências do
    FastAPI; por isso a verificação é feita em nível ASGI.
    """

    def __init__(self, app: ASGIApp, *, path_prefix: str, expected_key: str | None) -> None:
        self.app = app
        self.path_prefix = path_prefix
        self.expected_key = expected_key

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and self.expected_key
            and scope.get("path", "").startswith(self.path_prefix)
        ):
            request = StarletteRequest(scope)
            if not api_key_matches(request.headers.get(API_KEY_HEADER), self.expected_key):
                response = problem_response(
                    request,
                    status=401,
                    problem_type="unauthorized",
                    title=UnauthorizedError.title,
                    detail=UnauthorizedError.default_detail,
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
