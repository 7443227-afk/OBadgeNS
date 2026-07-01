from __future__ import annotations

import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from fastapi import APIRouter, Response, status

from app.config import DATA_BASE, get_obns_env, get_registry_db_path
from app.database import close_connection, get_database_connection


APP_STARTED_AT = datetime.now(timezone.utc)


def _isoformat(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _check_database() -> dict[str, Any]:
    conn = None
    db_path = get_registry_db_path()
    try:
        conn = get_database_connection(db_path)
        conn.execute("SELECT 1").fetchone()
        return {
            "status": "ok",
            "path": str(db_path),
        }
    except Exception as exc:
        return {
            "status": "error",
            "path": str(db_path),
            "error": exc.__class__.__name__,
        }
    finally:
        if conn is not None:
            close_connection(conn)


def _check_disk(get_data_dir: Callable[[], Path]) -> dict[str, Any]:
    data_dir = get_data_dir()
    probe_path = data_dir if data_dir.exists() else data_dir.parent
    try:
        usage = shutil.disk_usage(probe_path)
        return {
            "status": "ok",
            "path": str(data_dir),
            "total_bytes": usage.total,
            "used_bytes": usage.used,
            "free_bytes": usage.free,
        }
    except Exception as exc:
        return {
            "status": "error",
            "path": str(data_dir),
            "error": exc.__class__.__name__,
        }


def create_health_router(
    *,
    get_data_dir: Callable[[], Path] = lambda: DATA_BASE,
) -> APIRouter:
    router = APIRouter(tags=["health"])

    @router.get("/health")
    def health(response: Response) -> dict[str, Any]:
        database = _check_database()
        disk = _check_disk(get_data_dir)
        app_started_at = APP_STARTED_AT
        uptime_seconds = max(0.0, (datetime.now(timezone.utc) - app_started_at).total_seconds())
        checks = {
            "database": database,
            "disk": disk,
        }
        overall_status = "ok" if all(check.get("status") == "ok" for check in checks.values()) else "degraded"
        if overall_status != "ok":
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

        return {
            "status": overall_status,
            "environment": get_obns_env(),
            "version": os.environ.get("OBNS_VERSION", "development"),
            "started_at": _isoformat(app_started_at),
            "uptime_seconds": uptime_seconds,
            "checks": checks,
        }

    @router.get("/health/ready")
    def readiness(response: Response) -> dict[str, Any]:
        database = _check_database()
        ready = database.get("status") == "ok"
        if not ready:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {
            "status": "ready" if ready else "not_ready",
            "checks": {
                "database": database,
            },
        }

    return router
