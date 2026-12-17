import uuid

import httpx


async def test_validation_error_is_problem_json(client: httpx.AsyncClient) -> None:
    r = await client.post("/eco", json={"nome": "", "extra": 1})
    assert r.status_code == 422
    assert r.headers["content-type"].startswith("application/problem+json")
    body = r.json()
    assert body["type"].endswith("/validation")
    assert body["status"] == 422
    assert body["instance"] == "/eco"
    uuid.UUID(body["correlation_id"])
    campos = {e["campo"] for e in body["errors"]}
    assert {"nome", "extra"} <= campos


async def test_internal_error_hides_details(client: httpx.AsyncClient) -> None:
    r = await client.get("/explode")
    assert r.status_code == 500
    assert r.headers["content-type"].startswith("application/problem+json")
    body = r.json()
    assert "passwd" not in r.text
    assert body["type"].endswith("/internal")
    assert "errors" not in body
    assert body["correlation_id"] == r.headers["x-correlation-id"]


async def test_upstream_unavailable_is_503(client: httpx.AsyncClient) -> None:
    r = await client.get("/upstream")
    assert r.status_code == 503
    assert r.json()["type"].endswith("/upstream-unavailable")


async def test_not_found_is_problem(client: httpx.AsyncClient) -> None:
    r = await client.get("/nao-existe")
    assert r.status_code == 404
    assert r.headers["content-type"].startswith("application/problem+json")
