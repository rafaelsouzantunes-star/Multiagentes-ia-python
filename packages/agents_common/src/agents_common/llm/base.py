"""Interface única de acesso ao LLM (Princípio IV): a lógica de negócio não vê o SDK."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

UNTRUSTED_OPEN = "<<<DADOS_NAO_CONFIAVEIS:{label}>>>"
UNTRUSTED_CLOSE = "<<<FIM_DADOS_NAO_CONFIAVEIS:{label}>>>"


@dataclass(frozen=True)
class LLMUsage:
    """Consumo de uma chamada ao modelo."""

    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: int

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    def __add__(self, other: LLMUsage) -> LLMUsage:
        return LLMUsage(
            model=self.model,
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            latency_ms=self.latency_ms + other.latency_ms,
        )


ZERO_USAGE = LLMUsage(model="", input_tokens=0, output_tokens=0, latency_ms=0)


class LLMError(Exception):
    """Erro genérico da camada LLM."""


class LLMUnavailableError(LLMError):
    """Serviço de IA indisponível (rede, timeout, 429/5xx após retentativas, credencial)."""


class LLMOutputError(LLMError):
    """O modelo respondeu, mas a saída não validou contra o schema esperado."""


class LLMClient(Protocol):
    """Contrato de geração estruturada usado por todos os agentes."""

    async def generate_structured(
        self,
        system_prompt: str,
        user_content: str,
        output_model: type[T],
    ) -> tuple[T, LLMUsage]:
        """Gera uma saída validada por ``output_model``.

        Raises:
            LLMUnavailableError: o serviço não respondeu após as retentativas.
            LLMOutputError: a saída do modelo não é válida para o schema.
        """
        ...


def untrusted_block(label: str, content: str) -> str:
    """Delimita conteúdo externo (usuário, especialistas, catálogo) como dado não confiável.

    Marcadores com o mesmo formato presentes no conteúdo são neutralizados, impedindo que
    o texto "feche" o bloco e se passe por instrução.
    """
    sanitized = content.replace("<<<", "‹‹‹").replace(">>>", "›››")
    return (
        f"{UNTRUSTED_OPEN.format(label=label)}\n{sanitized}\n{UNTRUSTED_CLOSE.format(label=label)}"
    )
