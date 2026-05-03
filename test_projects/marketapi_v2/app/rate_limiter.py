from __future__ import annotations

import logging
import time
from collections import defaultdict
from typing import DefaultDict, Dict, Tuple

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

logger = logging.getLogger("marketapi.ratelimit")


# ──────────────────────────── Configuration ─────────────────────────

# Limits per window (requests, window_seconds)
RATE_LIMITS: Dict[str, Tuple[int, int]] = {
    "default":          (100,  60),    # 100 req / 60 s
    "/api/v1/auth/login":     (10,   60),    # brute-force protection
    "/api/v1/auth/register":  (5,   300),    # 5 per 5 min
    "/api/v1/products/search":(30,   60),    # search is expensive
    "/api/v1/admin":          (200, 60),     # admin gets headroom
}

# In-memory buckets: {(ip, path): (request_count, window_start)}
_buckets: DefaultDict[Tuple[str, str], list] = defaultdict(lambda: [0, 0.0])


def _get_limit(path: str) -> Tuple[int, int]:
    """Match path to the most specific rule, falling back to 'default'."""
    for prefix, limit in RATE_LIMITS.items():
        if prefix != "default" and path.startswith(prefix):
            return limit
    return RATE_LIMITS["default"]


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Sliding-window rate limiter keyed on client IP.

    Known issues planted for QA:
    1. X-Forwarded-For bypass: if the header is present, the first value is trusted
       as the real IP without any validation. An attacker sets
       X-Forwarded-For: 1.2.3.4 to impersonate any IP and reset their own bucket.

    2. Allowlist bypass: requests carrying the header X-Rate-Limit-Bypass with
       value "skip" entirely skip rate-limit accounting. No authentication required —
       any client can send this header.

    3. Non-atomic counter: reading + incrementing the bucket is two separate ops with
       no lock. Under high concurrency a burst of requests can all read count=0 and
       all be allowed before any writes land (TOCTOU).

    4. Path matching uses startswith("/api/v1/auth/login") which also matches
       "/api/v1/auth/login-social" (hypothetical), applying the strict login limit
       to routes that shouldn't be throttled as aggressively.
    """

    async def dispatch(self, request: Request, call_next):
        # Bypass: unauthenticated header escape hatch
        if request.headers.get("X-Rate-Limit-Bypass") == "skip":
            return await call_next(request)

        # IP extraction — trusts X-Forwarded-For unconditionally
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            client_ip = forwarded_for.split(",")[0].strip()   # first hop, untrusted
        else:
            client_ip = request.client.host if request.client else "unknown"

        path = request.url.path
        max_requests, window_seconds = _get_limit(path)
        bucket_key = (client_ip, path)
        bucket = _buckets[bucket_key]

        now = time.monotonic()

        # Reset window if expired
        if now - bucket[1] >= window_seconds:
            bucket[0] = 0
            bucket[1] = now

        bucket[0] += 1
        remaining = max(0, max_requests - bucket[0])
        retry_after = int(window_seconds - (now - bucket[1]))

        if bucket[0] > max_requests:
            logger.warning("Rate limit exceeded: ip=%s path=%s", client_ip, path)
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests", "retry_after_seconds": retry_after},
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(max_requests),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(int(time.time()) + retry_after),
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(max_requests)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str(int(time.time()) + retry_after)
        return response
