"""Camada de acesso ao LLM."""

from agents_common.llm.base import (
    ZERO_USAGE,
    LLMClient,
    LLMError,
    LLMOutputError,
    LLMUnavailableError,
    LLMUsage,
    untrusted_block,
)
from agents_common.llm.fake import FakeLLMClient

__all__ = [
    "ZERO_USAGE",
    "FakeLLMClient",
    "LLMClient",
    "LLMError",
    "LLMOutputError",
    "LLMUnavailableError",
    "LLMUsage",
    "untrusted_block",
]
