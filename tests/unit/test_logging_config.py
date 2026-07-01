from __future__ import annotations

import json
import logging

from fastapi.testclient import TestClient
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.logging_config import JsonFormatter, REQUEST_ID_HEADER, RequestIdFilter, request_id_var
from app.main import app


def test_request_logging_middleware_preserves_or_generates_request_id(caplog):
    client = TestClient(app)

    with caplog.at_level(logging.INFO, logger="obns.access"):
        response = client.get("/health/ready", headers={REQUEST_ID_HEADER: "test-request-id"})

    assert response.status_code == 200
    assert response.headers[REQUEST_ID_HEADER] == "test-request-id"
    access_records = [record for record in caplog.records if record.name == "obns.access"]
    assert access_records
    assert access_records[-1].request_id == "test-request-id"
    assert access_records[-1].method == "GET"
    assert access_records[-1].path == "/health/ready"
    assert access_records[-1].status_code == 200
    assert isinstance(access_records[-1].duration_ms, float)


def test_request_logging_middleware_generates_request_id_when_missing():
    client = TestClient(app)

    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.headers[REQUEST_ID_HEADER]


def test_cors_middleware_uses_configured_origin_for_get(monkeypatch):
    from app import config

    configured_origin = "https://admin.example.test"
    monkeypatch.setenv("OBNS_CORS_ORIGINS", configured_origin)

    cors_app = FastAPI()

    @cors_app.get("/health/ready")
    async def ready():
        return {"status": "ready"}

    cors_app.add_middleware(
        CORSMiddleware,
        allow_origins=config.get_cors_origins(),
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    client = TestClient(cors_app)
    response = client.options(
        "/health/ready",
        headers={
            "Origin": configured_origin,
            "Access-Control-Request-Method": "GET",
        },
    )

    assert config.get_cors_origins() == [configured_origin]
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == configured_origin


def test_json_formatter_emits_structured_log_line():
    request_id_var.set("json-request-id")
    record = logging.LogRecord(
        name="obns.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello %s",
        args=("world",),
        exc_info=None,
    )
    RequestIdFilter().filter(record)
    record.method = "GET"
    record.path = "/health"
    record.status_code = 200
    record.duration_ms = 1.5

    payload = json.loads(JsonFormatter().format(record))

    assert payload["level"] == "INFO"
    assert payload["logger"] == "obns.test"
    assert payload["message"] == "hello world"
    assert payload["request_id"] == "json-request-id"
    assert payload["method"] == "GET"
    assert payload["path"] == "/health"
    assert payload["status_code"] == 200
    assert payload["duration_ms"] == 1.5