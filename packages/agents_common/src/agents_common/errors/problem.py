"""Erros padronizados (RFC 9457 / 7807) e handlers FastAPI comuns aos três agentes."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from agents_common.observability.correlation import get_correlation_id
from agents_common.observability.logging import get_logger

PROBLEM_CONTENT_TYPE = "application/problem+json"
PROBLEM_BASE_URI = "https://errors.multiagentes.local/"

logger = get_logger(__name__)


class ErroCampo(BaseModel):
    campo: str
    mensagem: str


class ProblemDetails(BaseModel):
    """Corpo de erro padronizado."""

    type: str = Field(description="URI que identifica o tipo do erro")
    title: str
    status: int
    detail: str
    instance: str | None = None
    correlation_id: str
    errors: list[ErroCampo] | None = None


class AppError(Exception):
    """Erro de aplicação convertido em ProblemDetails."""

    status_code = 500
    problem_type = "internal"
    title = "Erro interno"
    default_detail = "Ocorreu um erro inesperado. Tente novamente em instantes."

    def __init__(self, detail: str | None = None) -> None:
        super().__init__(detail or self.default_detail)
        self.detail = detail or self.default_detail


class UnauthorizedError(AppError):
    status_code = 401
    problem_type = "unauthorized"
    title = "Não autorizado"
    default_detail = "Credencial ausente ou inválida."


class NotFoundError(AppError):
    status_code = 404
    problem_type = "not-found"
    title = "Não encontrado"
    default_detail = "Recurso não encontrado."


class RateLimitedError(AppError):
    status_code = 429
    problem_type = "rate-limited"
    title = "Muitas requisições"
    default_detail = "Muitas requisições em pouco tempo. Tente novamente em instantes."


class UpstreamUnavailableError(AppError):
    status_code = 503
    problem_type = "upstream-unavailable"
    title = "Serviço indisponível"
    default_detail = (
        "O serviço de inteligência artificial está indisponível no momento. "
        "Tente novamente em alguns minutos."
    )


def problem_response(
    request: Request,
    *,
    status: int,
    problem_type: str,
    title: str,
    detail: str,
    errors: list[ErroCampo] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Monta a resposta ``application/problem+json``."""
    body = ProblemDetails(
        type=PROBLEM_BASE_URI + problem_type,
        title=title,
        status=status,
        detail=detail,
        instance=request.url.path,
        correlation_id=get_correlation_id(),
        errors=errors,
    )
    return JSONResponse(
        status_code=status,
        content=body.model_dump(exclude_none=True),
        media_type=PROBLEM_CONTENT_TYPE,
        headers=headers,
    )


def _field_name(loc: tuple[Any, ...] | list[Any]) -> str:
    parts = [str(p) for p in loc if p not in ("body", "query", "path", "header")]
    return ".".join(parts) or "body"


_PT_MESSAGES = {
    "missing": "campo obrigatório",
    "string_too_short": "não pode ser vazio",
    "string_too_long": "excede o tamanho máximo permitido",
    "extra_forbidden": "campo não permitido",
    "string_type": "deve ser um texto",
    "json_invalid": "JSON inválido",
    "model_attributes_type": "corpo da requisição deve ser um objeto JSON",
    "string_pattern_mismatch": "não pode ser vazio nem conter caracteres de controle",
}


async def _validation_handler(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):
        return await _unhandled_handler(request, exc)
    errors = []
    for err in exc.errors():
        message = _PT_MESSAGES.get(err.get("type", ""))
        if message is None:
            raw = str(err.get("msg", "valor inválido"))
            message = raw.removeprefix("Value error, ")
        errors.append(ErroCampo(campo=_field_name(err.get("loc", ())), mensagem=message))
    return problem_response(
        request,
        status=422,
        problem_type="validation",
        title="Entrada inválida",
        detail="A requisição contém campos inválidos. Verifique os campos indicados.",
        errors=errors,
    )


async def _app_error_handler(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, AppError):
        return await _unhandled_handler(request, exc)
    return problem_response(
        request,
        status=exc.status_code,
        problem_type=exc.problem_type,
        title=exc.title,
        detail=exc.detail,
    )


_HTTP_TYPES = {
    401: ("unauthorized", "Não autorizado"),
    404: ("not-found", "Não encontrado"),
    405: ("method-not-allowed", "Método não permitido"),
    429: ("rate-limited", "Muitas requisições"),
    503: ("upstream-unavailable", "Serviço indisponível"),
}


async def _http_error_handler(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, StarletteHTTPException):
        return await _unhandled_handler(request, exc)
    if exc.status_code == 400:
        # Corpo ilegível (ex.: bytes inválidos): mesmo contrato de entrada inválida (422).
        return problem_response(
            request,
            status=422,
            problem_type="validation",
            title="Entrada inválida",
            detail="Não foi possível ler o corpo da requisição como JSON.",
            errors=[ErroCampo(campo="body", mensagem="JSON inválido")],
        )
    problem_type, title = _HTTP_TYPES.get(exc.status_code, ("http-error", "Erro HTTP"))
    detail = exc.detail if isinstance(exc.detail, str) else title
    return problem_response(
        request,
        status=exc.status_code,
        problem_type=problem_type,
        title=title,
        detail=detail,
        headers=dict(exc.headers) if exc.headers else None,
    )


async def _unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("erro_nao_tratado", erro=type(exc).__name__, caminho=request.url.path)
    return problem_response(
        request,
        status=500,
        problem_type="internal",
        title="Erro interno",
        detail=AppError.default_detail,
    )


def install_exception_handlers(app: FastAPI) -> None:
    """Registra os handlers de erro padronizados na app."""
    app.add_exception_handler(RequestValidationError, _validation_handler)
    app.add_exception_handler(AppError, _app_error_handler)
    app.add_exception_handler(StarletteHTTPException, _http_error_handler)
    app.add_exception_handler(Exception, _unhandled_handler)


PROBLEM_RESPONSES: dict[int | str, dict[str, Any]] = {
    code: {
        "model": ProblemDetails,
        "description": desc,
        "content": {
            PROBLEM_CONTENT_TYPE: {"schema": {"$ref": "#/components/schemas/ProblemDetails"}}
        },
    }
    for code, desc in {
        401: "Não autorizado",
        422: "Entrada inválida",
        429: "Muitas requisições",
        500: "Erro interno",
        503: "Serviço indisponível",
    }.items()
}
