"""FakeLLMClient programável para testes determinísticos (sem chamar a OpenAI)."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar

from pydantic import BaseModel

from agents_common.llm.base import LLMOutputError, LLMUsage

T = TypeVar("T", bound=BaseModel)

Responder = Callable[[str, str, type[BaseModel]], "BaseModel | dict[str, Any] | Exception"]
ScriptItem = BaseModel | dict[str, Any] | Exception | Responder


@dataclass
class FakeCall:
    system_prompt: str
    user_content: str
    output_model: type[BaseModel]


@dataclass
class FakeLLMClient:
    """Devolve respostas programadas, na ordem, ou via ``responder``.

    - ``script``: fila de itens consumida a cada chamada (modelo, dict, exceção ou callable).
    - ``responder``: função usada quando a fila está vazia.
    - ``latency``: atraso artificial em segundos.
    """

    script: list[ScriptItem] = field(default_factory=list)
    responder: Responder | None = None
    latency: float = 0.0
    usage: LLMUsage = field(
        default_factory=lambda: LLMUsage(
            model="fake", input_tokens=10, output_tokens=5, latency_ms=1
        )
    )
    calls: list[FakeCall] = field(default_factory=list)

    async def generate_structured(
        self,
        system_prompt: str,
        user_content: str,
        output_model: type[T],
    ) -> tuple[T, LLMUsage]:
        self.calls.append(FakeCall(system_prompt, user_content, output_model))
        if self.latency:
            await asyncio.sleep(self.latency)

        item: Any
        if self.script:
            item = self.script.pop(0)
        elif self.responder is not None:
            item = self.responder
        else:
            raise AssertionError("FakeLLMClient chamado sem resposta programada")

        if callable(item) and not isinstance(item, BaseModel | type):
            item = item(system_prompt, user_content, output_model)
        if isinstance(item, Exception):
            raise item
        if isinstance(item, output_model):
            return item, self.usage
        data = item.model_dump() if isinstance(item, BaseModel) else item
        try:
            return output_model.model_validate(data), self.usage
        except ValueError as exc:
            raise LLMOutputError(f"saída inválida para {output_model.__name__}") from exc

    @property
    def call_count(self) -> int:
        return len(self.calls)
