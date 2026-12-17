"""Erros padronizados (ProblemDetails)."""

from agents_common.errors.problem import (
    PROBLEM_CONTENT_TYPE,
    PROBLEM_RESPONSES,
    AppError,
    ErroCampo,
    NotFoundError,
    ProblemDetails,
    RateLimitedError,
    UnauthorizedError,
    UpstreamUnavailableError,
    install_exception_handlers,
    problem_response,
)

__all__ = [
    "PROBLEM_CONTENT_TYPE",
    "PROBLEM_RESPONSES",
    "AppError",
    "ErroCampo",
    "NotFoundError",
    "ProblemDetails",
    "RateLimitedError",
    "UnauthorizedError",
    "UpstreamUnavailableError",
    "install_exception_handlers",
    "problem_response",
]
