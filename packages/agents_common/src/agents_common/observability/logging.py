"""Configuração do structlog com saída JSON (nível, agente, timestamp, correlation_id)."""

from __future__ import annotations

import logging
import sys
from collections.abc import MutableMapping
from typing import Any

import structlog

_SENSITIVE_KEYS = {"api_key", "openai_api_key", "authorization", "x-api-key", "password", "senha"}


def _drop_sensitive_keys(
    _: Any, __: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    for key in list(event_dict):
        if key.lower() in _SENSITIVE_KEYS:
            event_dict[key] = "***"
    return event_dict


class _CurrentStdoutLogger:
    """Imprime no ``sys.stdout`` vigente a cada chamada (não guarda o stream).

    Guardar o stream da configuração quebra quando ele é trocado depois
    (ex.: captura de saída do pytest), gerando "I/O operation on closed file".
    """

    def msg(self, message: str) -> None:
        print(message, file=sys.stdout, flush=True)

    log = debug = info = warn = warning = msg
    fatal = failure = err = error = critical = exception = msg


def _current_stdout_logger_factory(*_: Any) -> _CurrentStdoutLogger:
    return _CurrentStdoutLogger()


class _CurrentStdoutHandler(logging.StreamHandler[Any]):
    """StreamHandler que sempre escreve no ``sys.stdout`` vigente."""

    @property
    def stream(self) -> Any:
        return sys.stdout

    @stream.setter
    def stream(self, _: Any) -> None:
        pass


def configure_logging(agent_name: str, level: str = "INFO") -> None:
    """Configura structlog e o logging padrão para emitir JSON em stdout."""
    numeric_level = logging.getLevelNamesMapping().get(level.upper(), logging.INFO)

    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True, key="timestamp"),
        _drop_sensitive_keys,
    ]

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.EventRenamer("mensagem"),
            structlog.processors.JSONRenderer(ensure_ascii=False),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(numeric_level),
        logger_factory=_current_stdout_logger_factory,
        cache_logger_on_first_use=False,
    )
    structlog.contextvars.bind_contextvars(agente=agent_name)

    # Bibliotecas (uvicorn, httpx, a2a) passam a sair no mesmo formato JSON.
    handler = _CurrentStdoutHandler()
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=shared_processors,
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                structlog.processors.EventRenamer("mensagem"),
                structlog.processors.JSONRenderer(ensure_ascii=False),
            ],
        )
    )
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(numeric_level)
    for noisy in ("httpx", "httpx2", "httpcore", "openai"):
        logging.getLogger(noisy).setLevel(max(numeric_level, logging.WARNING))


def get_logger(name: str | None = None) -> Any:
    """Retorna um logger do structlog."""
    return structlog.get_logger(name)
