"""Registro em memória dos especialistas descobertos via Agent Card (FR-016, FR-017)."""

from __future__ import annotations

import asyncio
import contextlib
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

import httpx
from a2a.types import AgentCard

from agents_common.a2a import AGENT_CARD_PATH, card_from_dict
from agents_common.a2a.validation import agent_card_errors
from agents_common.observability.logging import get_logger

from orchestrator.domain.routing import EspecialistaResumo, SkillResumo

logger = get_logger(__name__)

Disponibilidade = Literal["disponivel", "indisponivel", "desconhecido"]


@dataclass
class RegistryEntry:
    base_url: str
    estado: Disponibilidade = "desconhecido"
    card: AgentCard | None = None
    card_dict: dict[str, Any] | None = None
    ultima_verificacao: datetime | None = None

    @property
    def name(self) -> str | None:
        return self.card.name if self.card is not None else None

    @property
    def skill_ids(self) -> list[str]:
        return [s.id for s in self.card.skills] if self.card is not None else []


class SpecialistRegistry:
    """Busca, valida e mantém os Agent Cards; redescobre periodicamente os indisponíveis."""

    def __init__(
        self,
        base_urls: list[str],
        http_client: httpx.AsyncClient,
        *,
        timeout_seconds: float = 5.0,
        refresh_seconds: float = 60.0,
    ) -> None:
        self._entries = {url: RegistryEntry(base_url=url) for url in base_urls}
        self._http = http_client
        self._timeout = timeout_seconds
        self._refresh_seconds = refresh_seconds
        self._task: asyncio.Task[None] | None = None

    # ---- descoberta -------------------------------------------------------------------
    async def discover(self, entry: RegistryEntry) -> None:
        url = entry.base_url + AGENT_CARD_PATH
        previous = entry.estado
        try:
            response = await self._http.get(url, timeout=self._timeout)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError("card não é um objeto JSON")
            errors = agent_card_errors(data)
            if errors:
                raise ValueError("card inválido: " + "; ".join(errors[:3]))
            entry.card = card_from_dict(data)
            entry.card_dict = data
            entry.estado = "disponivel"
        except (httpx.HTTPError, ValueError) as exc:
            entry.estado = "indisponivel"
            logger.warning(
                "especialista_indisponivel",
                base_url=entry.base_url,
                erro=type(exc).__name__,
                detalhe=str(exc)[:200],
            )
        entry.ultima_verificacao = datetime.now(UTC)
        if entry.estado != previous:
            logger.info(
                "especialista_estado",
                base_url=entry.base_url,
                agente=entry.name,
                de=previous,
                para=entry.estado,
                skills=entry.skill_ids,
            )

    async def discover_all(self) -> None:
        await asyncio.gather(*(self.discover(e) for e in self._entries.values()))

    async def refresh_unavailable(self) -> None:
        pending = [e for e in self._entries.values() if e.estado != "disponivel"]
        if pending:
            await asyncio.gather(*(self.discover(e) for e in pending))

    # ---- ciclo de vida ----------------------------------------------------------------
    def start(self) -> None:
        """Descoberta inicial + refresh periódico em background (não bloqueia a subida)."""
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name="specialist-registry")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    async def _run(self) -> None:
        await self.discover_all()
        while True:
            await asyncio.sleep(self._refresh_seconds)
            try:
                await self.refresh_unavailable()
            except Exception:  # o loop nunca deve morrer
                logger.exception("registro_refresh_erro")

    # ---- consultas --------------------------------------------------------------------
    def entries(self) -> list[RegistryEntry]:
        return list(self._entries.values())

    def find(self, name: str) -> RegistryEntry | None:
        for entry in self._entries.values():
            if entry.name == name:
                return entry
        return None

    def get_available(self, name: str) -> RegistryEntry | None:
        entry = self.find(name)
        return entry if entry is not None and entry.estado == "disponivel" else None

    def mark_unavailable(self, name: str) -> None:
        entry = self.find(name)
        if entry is not None and entry.estado != "indisponivel":
            entry.estado = "indisponivel"
            entry.ultima_verificacao = datetime.now(UTC)
            logger.warning("especialista_marcado_indisponivel", agente=name)

    def summaries(self) -> list[EspecialistaResumo]:
        result = []
        for entry in self._entries.values():
            if entry.estado != "disponivel" or entry.card is None:
                continue
            result.append(
                EspecialistaResumo(
                    nome=entry.card.name,
                    descricao=entry.card.description,
                    skills=[
                        SkillResumo(
                            id=s.id,
                            nome=s.name,
                            descricao=s.description,
                            exemplos=list(s.examples),
                        )
                        for s in entry.card.skills
                    ],
                )
            )
        return result

    async def health_check(self) -> Literal["ok", "degraded"]:
        entries = self._entries.values()
        return "ok" if entries and all(e.estado == "disponivel" for e in entries) else "degraded"
