from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field

from agents_common.app import create_base_app
from agents_common.errors import UpstreamUnavailableError


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nome: str = Field(min_length=1, max_length=5)


@pytest.fixture
def base_app() -> FastAPI:
    app = create_base_app(agent_name="teste", version="1.0.0", title="Teste", description="d")

    @app.post("/eco")
    async def eco(body: Entrada) -> dict[str, str]:
        return {"nome": body.nome}

    @app.get("/explode")
    async def explode() -> None:
        raise RuntimeError("segredo interno: /etc/passwd")

    @app.get("/upstream")
    async def upstream() -> None:
        raise UpstreamUnavailableError()

    return app


@pytest.fixture
async def client(base_app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=base_app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
