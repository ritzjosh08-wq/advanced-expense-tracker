"""Request timing: a Server-Timing header on every response, and a log line for slow requests.

The header splits each request into database time (with the number of queries, which makes
N+1 query patterns easy to spot) and the rest, so the browser's Network panel shows where
the time went. Requests slower than SLOW_REQUEST_MS (default 500) are logged.
"""

import logging
import os
import time
from contextvars import ContextVar
from dataclasses import dataclass

from sqlalchemy import event
from sqlalchemy.engine import Engine

log = logging.getLogger("app.timing")
SLOW_REQUEST_MS = float(os.getenv("SLOW_REQUEST_MS") or 500)


@dataclass
class Timings:
    db_ms: float = 0.0
    queries: int = 0


# Set per request; endpoints run in a worker thread with a copy of the context, so the
# Timings object itself is shared and updated in place.
current: ContextVar[Timings | None] = ContextVar("request_timings", default=None)


@event.listens_for(Engine, "before_cursor_execute")
def _query_started(conn, cursor, statement, parameters, context, executemany):
    conn.info.setdefault("query_started", []).append(time.perf_counter())


@event.listens_for(Engine, "after_cursor_execute")
def _query_finished(conn, cursor, statement, parameters, context, executemany):
    started = conn.info["query_started"].pop()
    timings = current.get()
    if timings is not None:
        timings.db_ms += (time.perf_counter() - started) * 1000
        timings.queries += 1


class TimingMiddleware:
    """Pure ASGI middleware (cheaper than BaseHTTPMiddleware, and streams are untouched)."""

    def __init__(self, app, allowed_origins: list[str]):
        self.app = app
        self.allowed_origins = set(allowed_origins)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        timings = Timings()
        token = current.set(timings)
        started = time.perf_counter()
        origin = dict(scope["headers"]).get(b"origin", b"").decode()
        status = 500

        async def send_with_timing(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                total = (time.perf_counter() - started) * 1000
                value = (
                    f'app;dur={total - timings.db_ms:.1f}, '
                    f'db;dur={timings.db_ms:.1f};desc="{timings.queries} queries", '
                    f"total;dur={total:.1f}"
                )
                headers = list(message.get("headers", []))
                headers.append((b"server-timing", value.encode()))
                # Lets the frontend's own origin read the timings in the browser.
                if origin in self.allowed_origins:
                    headers.append((b"timing-allow-origin", origin.encode()))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_with_timing)
        finally:
            total = (time.perf_counter() - started) * 1000
            current.reset(token)
            if total >= SLOW_REQUEST_MS:
                log.warning(
                    "slow request: %s %s -> %s in %.0f ms (db %.0f ms, %d queries)",
                    scope["method"], scope["path"], status, total, timings.db_ms, timings.queries,
                )
