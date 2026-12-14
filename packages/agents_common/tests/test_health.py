from typing import Literal

import httpx
from fastapi import FastAPI


async def test_health_ok(client: httpx.AsyncClient) -> None:
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "agente": "teste", "versao": "1.0.0"}


async def test_ready_without_checks(client: httpx.AsyncClient) -> None:
    r = await client.get("/ready")
    assert r.status_code == 200
    assert r.json() == {"status": "ready", "checks": {}}


async def test_ready_degraded_still_ready(base_app: FastAPI, client: httpx.AsyncClient) -> None:
    async def degraded() -> Literal["degraded"]:
        return "degraded"

    base_app.state.health.register("especialistas", degraded)
    r = await client.get("/ready")
    assert r.status_code == 200
    assert r.json()["checks"] == {"especialistas": "degraded"}


async def test_ready_fail_returns_503(base_app: FastAPI, client: httpx.AsyncClient) -> None:
    async def fail() -> Literal["fail"]:
        return "fail"

    async def boom() -> Literal["ok"]:
        raise RuntimeError

    base_app.state.health.register("config", fail)
    base_app.state.health.register("catalogo", boom)
    r = await client.get("/ready")
    assert r.status_code == 503
    assert r.json() == {"status": "not_ready", "checks": {"config": "fail", "catalogo": "fail"}}
