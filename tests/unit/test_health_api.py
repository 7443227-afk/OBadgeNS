from __future__ import annotations

from fastapi.testclient import TestClient

from app.routes import health as health_routes
from app.main import app


def test_health_reports_app_db_disk_and_uptime(tmp_path, monkeypatch):
    monkeypatch.setenv("OBNS_REGISTRY_DB", str(tmp_path / "registry.db"))
    monkeypatch.setenv("OBNS_VERSION", "test-version")

    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["version"] == "test-version"
    assert payload["uptime_seconds"] >= 0
    assert payload["checks"]["database"]["status"] == "ok"
    assert payload["checks"]["disk"]["status"] == "ok"
    assert payload["checks"]["disk"]["free_bytes"] > 0


def test_readiness_checks_database(tmp_path, monkeypatch):
    monkeypatch.setenv("OBNS_REGISTRY_DB", str(tmp_path / "registry.db"))

    client = TestClient(app)
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.json()["checks"]["database"]["status"] == "ok"


def test_health_and_readiness_return_503_when_database_is_unavailable(monkeypatch):
    def failing_database_check():
        return {"status": "error", "path": ":memory:", "error": "OperationalError"}

    monkeypatch.setattr(health_routes, "_check_database", failing_database_check)

    client = TestClient(app)

    health_response = client.get("/health")
    assert health_response.status_code == 503
    assert health_response.json()["status"] == "degraded"
    assert health_response.json()["checks"]["database"]["status"] == "error"

    readiness_response = client.get("/health/ready")
    assert readiness_response.status_code == 503
    assert readiness_response.json()["status"] == "not_ready"
    assert readiness_response.json()["checks"]["database"]["status"] == "error"
