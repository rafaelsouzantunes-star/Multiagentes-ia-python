"""Redação de dados pessoais para logs (FR-029): nunca registrar nome ou pergunta."""

from __future__ import annotations

import hashlib


def redact(text: str | None) -> dict[str, int | str]:
    """Substitui o texto por tamanho e um hash curto (permite correlacionar sem expor)."""
    if not text:
        return {"tamanho": 0, "hash": ""}
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:10]
    return {"tamanho": len(text), "hash": digest}
