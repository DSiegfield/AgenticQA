from __future__ import annotations

import logging
import sys
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.routers import (admin, addresses, analytics, auth, bulk_import, cart,
    notifications, orders, products, promotions, reports, reviews, shipping, users, webhooks)
from app.middleware import RequestContextMiddleware
from app.rate_limiter import RateLimitMiddleware

# ──────────────────────────── Logging ────────────────────────

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("marketapi")


# ──────────────────────────── Lifespan ────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "Starting %s v%s [%s]",
        settings.APP_NAME,
        settings.VERSION,
        settings.ENVIRONMENT,
    )
    yield
    logger.info("%s shutting down", settings.APP_NAME)


# ──────────────────────────── App ────────────────────────────

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    description=(
        "MarketAPI — multi-vendor e-commerce backend. "
        "Handles products, orders, users, and analytics."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — open for development; tighten in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestContextMiddleware)
app.add_middleware(RateLimitMiddleware)


# ──────────────────────────── Request timing ────────────────

@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000
    response.headers["X-Process-Time-Ms"] = f"{duration_ms:.2f}"
    return response


# ──────────────────────────── Global error handler ──────────

@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "type": type(exc).__name__},
    )


# ──────────────────────────── Routers ────────────────────────

PREFIX = "/api/v1"

app.include_router(auth.router, prefix=PREFIX)
app.include_router(products.router, prefix=PREFIX)
app.include_router(orders.router, prefix=PREFIX)
app.include_router(users.router, prefix=PREFIX)
app.include_router(reports.router, prefix=PREFIX)
app.include_router(cart.router, prefix=PREFIX)
app.include_router(reviews.router, prefix=PREFIX)
app.include_router(admin.router, prefix=PREFIX)
app.include_router(shipping.router, prefix=PREFIX)
app.include_router(notifications.router, prefix=PREFIX)
app.include_router(webhooks.router, prefix=PREFIX)
app.include_router(analytics.router, prefix=PREFIX)
app.include_router(promotions.router, prefix=PREFIX)
app.include_router(addresses.router, prefix=PREFIX)
app.include_router(bulk_import.router, prefix=PREFIX)


# ──────────────────────────── Health & meta ──────────────────

@app.get("/health", tags=["Meta"])
async def health():
    return {"status": "ok", "version": settings.VERSION}


@app.get("/api/v1/system/info", tags=["Meta"])
async def system_info(x_internal_token: str | None = None):
    """
    Intended for internal monitoring only.
    Bug: any request carrying the X-Internal-Token header with value starting
    with 'internal-' returns full configuration details without further auth.
    """
    if x_internal_token and x_internal_token.startswith("internal-"):
        return {
            "app": settings.APP_NAME,
            "version": settings.VERSION,
            "environment": settings.ENVIRONMENT,
            "algorithm": settings.ALGORITHM,
            "token_expire_minutes": settings.ACCESS_TOKEN_EXPIRE_MINUTES,
            "debug": settings.DEBUG,
        }
    return {"app": settings.APP_NAME, "version": settings.VERSION}
