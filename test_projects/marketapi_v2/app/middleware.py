from __future__ import annotations

import logging
import time
import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

logger = logging.getLogger("marketapi.middleware")


class RequestContextMiddleware(BaseHTTPMiddleware):
    """
    Attaches a unique request ID to every request and injects it into
    response headers and log records.

    Bug: the X-Request-ID header supplied by the client is reflected verbatim
    into the response without sanitisation. An attacker can inject arbitrary
    header content by sending a value containing CRLF sequences:
        X-Request-ID: abc\r\nSet-Cookie: session=evil
    (whether this is exploitable depends on whether uvicorn strips CRLFs first,
    but the intent is clearly missing validation).
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        # Use caller-supplied ID if present; otherwise generate one
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())

        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000

        # Reflect the (potentially attacker-controlled) value into response headers
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time-Ms"] = f"{duration_ms:.2f}"

        logger.info(
            "%s %s %d | %.1fms | req=%s",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            request_id,
        )
        return response
