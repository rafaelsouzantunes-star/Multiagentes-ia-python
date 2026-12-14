"""Escolha de skill por palavras-chave (para log/metadata; não decide o domínio)."""

from __future__ import annotations

import unicodedata

from agents_common.a2a.card import SkillSpec


def _fold(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text.casefold())
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def pick_skill(skills: list[SkillSpec], pergunta: str, sugerida: str | None = None) -> str | None:
    """Usa a skill sugerida se existir; senão a skill com mais tags presentes na pergunta."""
    ids = {s.id for s in skills}
    if sugerida and sugerida in ids:
        return sugerida
    texto = _fold(pergunta)
    best, best_score = None, 0
    for skill in skills:
        score = sum(1 for tag in skill.tags if _fold(tag) in texto)
        if score > best_score:
            best, best_score = skill.id, score
    return best
