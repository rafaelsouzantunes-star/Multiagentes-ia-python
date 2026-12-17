"""Cliente OpenAI (Responses API + saída em JSON Schema) com timeout, retentativa e métricas."""

from __future__ import annotations

import time
from typing import Any, TypeVar

import openai
from pydantic import BaseModel, ValidationError
from tenacity import (
    AsyncRetrying,
    RetryError,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from agents_common.llm.base import LLMOutputError, LLMUnavailableError, LLMUsage
from agents_common.observability.logging import get_logger
from agents_common.settings import BaseAgentSettings

T = TypeVar("T", bound=BaseModel)

logger = get_logger(__name__)

TRANSIENT_ERRORS: tuple[type[Exception], ...] = (
    openai.RateLimitError,
    openai.InternalServerError,
    openai.APIConnectionError,  # inclui APITimeoutError
)


class OpenAIClient:
    """Implementação de ``LLMClient`` sobre o SDK oficial ``openai`` (async).

    - Retentativa com backoff exponencial + jitter apenas em 429, 5xx, conexão e timeout.
    - Sem retentativa em 4xx (requisição inválida, credencial, modelo inexistente).
    - A saída é validada contra o modelo Pydantic antes de ser devolvida.
    - Latência e tokens (``usage``) são registrados em log.
    """

    def __init__(
        self,
        settings: BaseAgentSettings,
        *,
        client: openai.AsyncOpenAI | None = None,
        backoff_initial: float = 0.5,
        backoff_max: float = 8.0,
    ) -> None:
        self._model = settings.openai_model
        self._temperature = settings.openai_temperature
        self._max_output_tokens = settings.openai_max_output_tokens
        self._max_retries = settings.openai_max_retries
        self._backoff_initial = backoff_initial
        self._backoff_max = backoff_max
        self._client = client or openai.AsyncOpenAI(
            api_key=settings.openai_api_key.get_secret_value(),
            timeout=settings.openai_timeout_seconds,
            max_retries=0,  # a política de retentativa é nossa (tenacity)
        )

    @property
    def model(self) -> str:
        return self._model

    async def aclose(self) -> None:
        await self._client.close()

    async def generate_structured(
        self,
        system_prompt: str,
        user_content: str,
        output_model: type[T],
    ) -> tuple[T, LLMUsage]:
        started = time.perf_counter()
        attempts = 0
        try:
            async for attempt in AsyncRetrying(
                retry=retry_if_exception_type(TRANSIENT_ERRORS),
                stop=stop_after_attempt(self._max_retries + 1),
                wait=wait_exponential_jitter(initial=self._backoff_initial, max=self._backoff_max),
                reraise=False,
            ):
                with attempt:
                    attempts = attempt.retry_state.attempt_number
                    response = await self._create(system_prompt, user_content, output_model)
        except RetryError as exc:
            last = exc.last_attempt.exception()
            logger.warning(
                "llm_indisponivel",
                modelo=self._model,
                erro=type(last).__name__,
                tentativas=attempts,
            )
            raise LLMUnavailableError("serviço de IA indisponível após retentativas") from last
        except openai.APIStatusError as exc:
            logger.error(
                "llm_erro",
                modelo=self._model,
                erro=type(exc).__name__,
                status_http=exc.status_code,
            )
            raise LLMUnavailableError("requisição ao serviço de IA recusada") from exc

        latency_ms = int((time.perf_counter() - started) * 1000)
        usage = self._usage(response, latency_ms)
        logger.info(
            "llm_chamada",
            modelo=self._model,
            schema=output_model.__name__,
            latencia_ms=latency_ms,
            tokens_entrada=usage.input_tokens,
            tokens_saida=usage.output_tokens,
            tentativas=attempts,
        )
        return self._parse(response, output_model), usage

    async def _create(
        self, system_prompt: str, user_content: str, output_model: type[BaseModel]
    ) -> Any:
        kwargs: dict[str, Any] = {
            "model": self._model,
            "instructions": system_prompt,
            "input": user_content,
            "max_output_tokens": self._max_output_tokens,
            "store": False,
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": output_model.__name__,
                    "schema": output_model.model_json_schema(),
                    "strict": False,
                }
            },
        }
        if self._temperature is not None:
            kwargs["temperature"] = self._temperature
        try:
            return await self._client.responses.create(**kwargs)
        except openai.BadRequestError as exc:
            # Alguns modelos não aceitam ``temperature``: desliga e tenta de novo uma vez.
            # Decide pelo que *esta* chamada enviou: em chamadas concorrentes, outra pode já
            # ter desligado ``self._temperature`` antes deste erro chegar.
            if "temperature" in kwargs and "temperature" in str(exc).lower():
                if self._temperature is not None:
                    logger.warning("llm_temperature_nao_suportada", modelo=self._model)
                    self._temperature = None
                kwargs.pop("temperature")
                return await self._client.responses.create(**kwargs)
            raise

    def _usage(self, response: Any, latency_ms: int) -> LLMUsage:
        usage = getattr(response, "usage", None)
        return LLMUsage(
            model=self._model,
            input_tokens=int(getattr(usage, "input_tokens", 0) or 0),
            output_tokens=int(getattr(usage, "output_tokens", 0) or 0),
            latency_ms=latency_ms,
        )

    def _parse(self, response: Any, output_model: type[T]) -> T:
        if getattr(response, "status", "completed") == "incomplete":
            raise LLMOutputError("resposta do modelo incompleta")
        text = getattr(response, "output_text", "") or ""
        try:
            return output_model.model_validate_json(text)
        except ValidationError as exc:
            logger.warning(
                "llm_saida_invalida", schema=output_model.__name__, erros=exc.error_count()
            )
            raise LLMOutputError(f"saída inválida para {output_model.__name__}") from exc
