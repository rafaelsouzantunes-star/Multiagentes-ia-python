import httpx
from fastapi import Depends, FastAPI
from starlette.middleware import Middleware

from agents_common.a2a.auth import ApiKeyMiddleware, api_key_matches, require_api_key
from agents_common.app import create_base_app


def _app() -> FastAPI:
    app = create_base_app(agent_name="t", version="1", title="t", description="d")

    @app.get("/protegido", dependencies=[Depends(require_api_key("chave-certa"))])
    async def protegido() -> dict[str, bool]:
        return {"ok": True}

    @app.get("/aberto", dependencies=[Depends(require_api_key(None))])
    async def aberto() -> dict[str, bool]:
        return {"ok": True}

    @app.post("/a2a/v1")
    async def rpc() -> dict[str, bool]:
        return {"ok": True}

    app.user_middleware.append(
        Middleware(ApiKeyMiddleware, path_prefix="/a2a/v1", expected_key="chave-a2a")
    )
    return app


async def _call(method: str, path: str, headers: dict[str, str] | None = None) -> httpx.Response:
    transport = httpx.ASGITransport(app=_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        return await c.request(method, path, headers=headers)


def test_compare_constant_time_helper() -> None:
    assert api_key_matches("a", "a")
    assert not api_key_matches("a", "b")
    assert not api_key_matches(None, "b")
    assert not api_key_matches("a", "")


async def test_dependency_missing_key_401() -> None:
    r = await _call("GET", "/protegido")
    assert r.status_code == 401
    assert r.headers["content-type"].startswith("application/problem+json")


async def test_dependency_wrong_key_401() -> None:
    assert (await _call("GET", "/protegido", {"X-API-Key": "errada"})).status_code == 401


async def test_dependency_valid_key() -> None:
    assert (await _call("GET", "/protegido", {"X-API-Key": "chave-certa"})).status_code == 200


async def test_dependency_disabled() -> None:
    assert (await _call("GET", "/aberto")).status_code == 200


async def test_middleware_protects_rpc_and_keeps_correlation() -> None:
    r = await _call("POST", "/a2a/v1")
    assert r.status_code == 401
    assert r.json()["correlation_id"] == r.headers["x-correlation-id"]
    ok = await _call("POST", "/a2a/v1", {"X-API-Key": "chave-a2a"})
    assert ok.status_code == 200
