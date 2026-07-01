from __future__ import annotations

import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


@dataclass(frozen=True)
class RateLimitRule:
    """Simple fixed-window rule scoped to one HTTP method and path."""

    method: str
    path: str
    limit: int
    window_seconds: int = 60
    label: str = "endpoint"

    def matches(self, request: Request) -> bool:
        return request.method.upper() == self.method.upper() and request.url.path == self.path


class InMemoryRateLimiter:
    """Small dependency-free sliding-window rate limiter.

    The limiter is intentionally local to one application process. It provides a
    useful production safety net for the standalone portfolio/demo deployment;
    multi-instance deployments can still place a shared edge limiter in front.
    """

    def __init__(self) -> None:
        self._hits: dict[tuple[str, str, str], Deque[float]] = defaultdict(deque)

    def check(self, *, client_id: str, rule: RateLimitRule, now: float | None = None) -> tuple[bool, int, int]:
        current_time = time.monotonic() if now is None else now
        key = (client_id, rule.method.upper(), rule.path)
        hits = self._hits[key]
        cutoff = current_time - rule.window_seconds

        while hits and hits[0] <= cutoff:
            hits.popleft()

        remaining = max(0, rule.limit - len(hits))
        if remaining <= 0:
            retry_after = max(1, int(rule.window_seconds - (current_time - hits[0]))) if hits else rule.window_seconds
            return False, 0, retry_after

        hits.append(current_time)
        return True, remaining - 1, 0


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Protect selected sensitive endpoints from abusive repeated requests."""

    def __init__(self, app, *, rules: list[RateLimitRule], enabled: bool = True):
        super().__init__(app)
        self.rules = rules
        self.enabled = enabled
        self.limiter = InMemoryRateLimiter()

    async def dispatch(self, request: Request, call_next) -> Response:
        if not self.enabled:
            return await call_next(request)

        rule = self._matching_rule(request)
        if rule is None:
            return await call_next(request)

        client_id = self._client_id(request)
        allowed, remaining, retry_after = self.limiter.check(client_id=client_id, rule=rule)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": f"Rate limit exceeded for {rule.label}"},
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(rule.limit),
                    "X-RateLimit-Remaining": "0",
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(rule.limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response

    def _matching_rule(self, request: Request) -> RateLimitRule | None:
        return next((rule for rule in self.rules if rule.matches(request)), None)

    def _client_id(self, request: Request) -> str:
        forwarded_for = request.headers.get("X-Forwarded-For", "").split(",", 1)[0].strip()
        if forwarded_for:
            return forwarded_for
        return request.client.host if request.client else "unknown"
