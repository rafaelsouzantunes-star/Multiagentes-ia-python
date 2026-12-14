"""Middleware ASGI de ``X-Correlation-ID`` e acesso ao ID da requisição corrente."""

from __future__ import annotations

import uuid
from contextvars import ContextVar

import structlog
from starlette.types import ASGIApp, Message, Receive, Scope, Send

CORRELATION_HEADER = "X-Correlation-ID"
_correlation_id: ContextVar[str | None] = ContextVar("correlation_id", default=None)


def parse_correlation_id(value: str | None) -> str | None:
    """Devolve o UUID normalizado se ``value`` for um UUID válido; senão ``None``."""
    if not value:
        return None
    try:
        return str(uuid.UUID(value.strip()))
    except ValueError:
        return None


def get_correlation_id() -> str:
    """ID de correlação da requisição corrente (gera um novo se não houver)."""
    current = _correlation_id.get()
    if current is None:
        current = str(uuid.uuid4())
        _correlation_id.set(current)
    return current


def set_correlation_id(value: str) -> None:
    """Define o ID de correlação no contexto atual (logs inclusive)."""
    _correlation_id.set(value)
    structlog.contextvars.bind_contextvars(correlation_id=value)


class CorrelationIdMiddleware:
    """Reaproveita um ``X-Correlation-ID`` válido ou gera um novo UUID.

    O ID é vinculado ao contexto do structlog e devolvido no cabeçalho da resposta.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming: str | None = None
        for name, value in scope.get("headers", []):
            if name.decode("latin-1").lower() == CORRELATION_HEADER.lower():
                incoming = value.decode("latin-1")
                break
        correlation_id = parse_correlation_id(incoming) or str(uuid.uuid4())

        token = _correlation_id.set(correlation_id)
        # Guarda os tokens para restaurar o valor anterior (requisições aninhadas no mesmo
        # contexto, como chamadas ASGI em processo, não podem apagar o ID de quem chamou).
        log_tokens = structlog.contextvars.bind_contextvars(correlation_id=correlation_id)
        scope.setdefault("state", {})["correlation_id"] = correlation_id

        response_started = False

        async def send_with_header(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
                headers = [
                    (k, v)
                    for k, v in message.get("headers", [])
                    if k.decode("latin-1").lower() != CORRELATION_HEADER.lower()
                ]
                headers.append((CORRELATION_HEADER.encode("latin-1"), correlation_id.encode()))
                message["headers"] = headers
            await send(message)

        try:
            await self.app(scope, receive, send_with_header)
        except Exception as exc:
            if response_started:
                raise
            # Erro não tratado: responde 500 padronizado aqui, ainda com o correlation_id.
            from starlette.requests import Request

            from agents_common.errors.problem import (
                AppError,
                problem_response,
            )
            from agents_common.observability.logging import get_logger

            get_logger(__name__).error(
                "erro_nao_tratado", erro=type(exc).__name__, caminho=scope.get("path")
            )
            response = problem_response(
                Request(scope),
                status=500,
                problem_type="internal",
                title="Erro interno",
                detail=AppError.default_detail,
            )
            await response(scope, receive, send_with_header)
        finally:
            structlog.contextvars.reset_contextvars(**log_tokens)
            _correlation_id.reset(token)
