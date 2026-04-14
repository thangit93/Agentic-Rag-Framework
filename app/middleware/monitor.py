"""
app/middleware/monitor.py
──────────────────────────
Request/Response monitoring middleware — the Observability Layer.

For every HTTP request this middleware:
  1. Generates a unique ``trace_id`` (UUID4).
  2. Records the start timestamp.
  3. Processes the request through the handler chain.
  4. Calculates ``processing_time_ms``.
  5. Logs all metrics as a structured Loguru record.
  6. If ``status_code >= 400``, triggers ``notify_error()`` (mocked).

Structured log fields
---------------------
  trace_id          | UUID string
  timestamp         | ISO-8601 UTC
  endpoint          | e.g. "POST /api/v1/chat"
  processing_time_ms| float, milliseconds
  status_code       | int
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp

from app.infrastructure.logger import logger


# ---------------------------------------------------------------------------
# Mock alerting function
# ---------------------------------------------------------------------------


def notify_error(
    trace_id: str,
    endpoint: str,
    status_code: int,
    processing_time_ms: float,
) -> None:
    """Mocked error notifier (e.g. PagerDuty / Slack alert).

    Replace the body with a real alerting integration when ready.
    """
    logger.critical(
        "<red>🚨 ERROR ALERT</red> | "
        "trace_id={trace_id} | "
        "endpoint={endpoint} | "
        "status_code={status_code} | "
        "processing_time_ms={processing_time_ms:.2f}",
        trace_id=trace_id,
        endpoint=endpoint,
        status_code=status_code,
        processing_time_ms=processing_time_ms,
    )


# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------


class MonitorMiddleware(BaseHTTPMiddleware):
    """ASGI middleware that logs metrics for every HTTP request."""

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        trace_id = str(uuid.uuid4())
        timestamp = datetime.now(tz=timezone.utc).isoformat()
        endpoint = f"{request.method} {request.url.path}"

        start_ns = time.perf_counter_ns()

        # Attach trace_id to request state so downstream handlers can use it.
        request.state.trace_id = trace_id

        try:
            response: Response = await call_next(request)
        except Exception as exc:  # pragma: no cover
            # Unhandled exception – log and re-raise so FastAPI can handle it.
            logger.exception(
                "Unhandled exception | trace_id={trace_id} | endpoint={endpoint}",
                trace_id=trace_id,
                endpoint=endpoint,
            )
            raise exc

        processing_time_ms = (time.perf_counter_ns() - start_ns) / 1_000_000

        logger.info(
            "REQUEST | trace_id={trace_id} | timestamp={timestamp} | "
            "endpoint={endpoint} | processing_time_ms={processing_time_ms:.2f} | "
            "status_code={status_code}",
            trace_id=trace_id,
            timestamp=timestamp,
            endpoint=endpoint,
            processing_time_ms=processing_time_ms,
            status_code=response.status_code,
        )

        if response.status_code >= 400:
            notify_error(
                trace_id=trace_id,
                endpoint=endpoint,
                status_code=response.status_code,
                processing_time_ms=processing_time_ms,
            )

        # Propagate trace_id in response headers for client-side correlation.
        response.headers["X-Trace-Id"] = trace_id
        return response
