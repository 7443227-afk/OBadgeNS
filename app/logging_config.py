from __future__ import annotations

import contextvars
import json
import logging
import time
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.config import get_log_format, get_log_level


REQUEST_ID_HEADER = "X-Request-ID"
request_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar("request_id", default=None)


class RequestIdFilter(logging.Filter):
    """Inject the current request id into all log records when available."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get() or "-"
        return True


class JsonFormatter(logging.Formatter):
    """Small dependency-free JSON formatter suitable for production logs."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
        }

        for key in ("method", "path", "status_code", "duration_ms", "client_ip"):
            if hasattr(record, key):
                payload[key] = getattr(record, key)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def configure_logging() -> None:
    """Configure application logging from OBNS_LOG_LEVEL / OBNS_LOG_FORMAT.

    Defaults remain human-readable for local development. Production deployments can
    set `OBNS_LOG_FORMAT=json` to emit one JSON object per line.
    """

    level_name = get_log_level()
    level = getattr(logging, level_name, logging.INFO)
    formatter: logging.Formatter
    if get_log_format() == "json":
        formatter = JsonFormatter()
    else:
        formatter = logging.Formatter(
            "%(asctime)s %(levelname)s [%(name)s] [request_id=%(request_id)s] %(message)s"
        )

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    handlers = root_logger.handlers or [logging.StreamHandler()]
    if not root_logger.handlers:
        root_logger.handlers = handlers

    request_filter = RequestIdFilter()
    for handler in handlers:
        handler.setLevel(level)
        handler.setFormatter(formatter)
        if not any(isinstance(existing_filter, RequestIdFilter) for existing_filter in handler.filters):
            handler.addFilter(request_filter)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Add request ids and emit structured access logs for every HTTP request."""

    def __init__(self, app, logger_name: str = "obns.access"):
        super().__init__(app)
        self.logger = logging.getLogger(logger_name)

    async def dispatch(self, request: Request, call_next: Callable[[Request], Any]) -> Response:
        request_id = request.headers.get(REQUEST_ID_HEADER) or uuid.uuid4().hex
        token = request_id_var.set(request_id)
        start = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        except Exception:
            self._log(request, status_code, start, exception=True)
            raise
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            if "response" in locals():
                response.headers[REQUEST_ID_HEADER] = request_id
                self._log(request, status_code, start, duration_ms=duration_ms)
            request_id_var.reset(token)

    def _log(
        self,
        request: Request,
        status_code: int,
        start: float,
        *,
        duration_ms: float | None = None,
        exception: bool = False,
    ) -> None:
        elapsed_ms = duration_ms if duration_ms is not None else round((time.perf_counter() - start) * 1000, 2)
        extra = {
            "method": request.method,
            "path": request.url.path,
            "status_code": status_code,
            "duration_ms": elapsed_ms,
            "client_ip": request.client.host if request.client else None,
        }
        if exception:
            self.logger.exception("HTTP request failed", extra=extra)
        else:
            self.logger.info("HTTP request completed", extra=extra)