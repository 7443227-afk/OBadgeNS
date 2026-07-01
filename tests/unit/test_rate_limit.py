from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.rate_limit import RateLimitMiddleware, RateLimitRule


def _rate_limited_app(*, enabled: bool = True) -> FastAPI:
    app = FastAPI()
    app.add_middleware(
        RateLimitMiddleware,
        enabled=enabled,
        rules=[RateLimitRule("POST", "/limited", limit=2, window_seconds=60, label="test endpoint")],
    )

    @app.post("/limited")
    async def limited():
        return {"ok": True}

    @app.post("/unlimited")
    async def unlimited():
        return {"ok": True}

    return app


def test_rate_limit_allows_until_configured_limit():
    client = TestClient(_rate_limited_app())

    first = client.post("/limited")
    second = client.post("/limited")
    third = client.post("/limited")

    assert first.status_code == 200
    assert first.headers["X-RateLimit-Remaining"] == "1"
    assert second.status_code == 200
    assert second.headers["X-RateLimit-Remaining"] == "0"
    assert third.status_code == 429
    assert third.headers["Retry-After"]
    assert third.json()["detail"] == "Rate limit exceeded for test endpoint"


def test_rate_limit_is_scoped_by_client_ip():
    client = TestClient(_rate_limited_app())

    headers_a = {"X-Forwarded-For": "203.0.113.10"}
    headers_b = {"X-Forwarded-For": "203.0.113.11"}

    assert client.post("/limited", headers=headers_a).status_code == 200
    assert client.post("/limited", headers=headers_a).status_code == 200
    assert client.post("/limited", headers=headers_a).status_code == 429
    assert client.post("/limited", headers=headers_b).status_code == 200


def test_rate_limit_ignores_unmatched_routes_and_can_be_disabled():
    limited_client = TestClient(_rate_limited_app())
    assert limited_client.post("/unlimited").status_code == 200
    assert limited_client.post("/unlimited").status_code == 200
    assert limited_client.post("/unlimited").status_code == 200

    disabled_client = TestClient(_rate_limited_app(enabled=False))
    assert disabled_client.post("/limited").status_code == 200
    assert disabled_client.post("/limited").status_code == 200
    assert disabled_client.post("/limited").status_code == 200