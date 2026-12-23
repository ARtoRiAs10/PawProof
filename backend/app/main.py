from __future__ import annotations

import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api import admin, auth, campaigns, files, public, review
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.rate_limit import limiter
from app.core.security import csrf_tokens_match
from app.db.session import engine

configure_logging()
logger = logging.getLogger("pawproof")

settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="PawProof: vet-bill fundraising for animal rescuers. Sandbox payments only.",
    docs_url="/api/docs" if settings.env != "production" else None,
    openapi_url="/api/openapi.json" if settings.env != "production" else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.allowed_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MUTATING = {"POST", "PUT", "PATCH", "DELETE"}
AUTH_PATHS = {"/api/auth/register", "/api/auth/login"}


@app.middleware("http")
async def security_and_logging_middleware(request: Request, call_next):
    started = time.perf_counter()
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    path = request.url.path
    method = request.method

    if path.startswith("/api") and method in MUTATING:
        cookie_token = request.cookies.get(settings.csrf_cookie)
        header_token = request.headers.get("x-csrf-token")
        if not csrf_tokens_match(cookie_token, header_token):
            return JSONResponse(
                status_code=403,
                content={"detail": "CSRF token missing or invalid. Fetch /api/auth/csrf first."},
            )

    if settings.rate_limit_enabled and path.startswith("/api"):
        host = request.client.host if request.client else "unknown"
        is_auth = path in AUTH_PATHS
        limit = settings.rate_limit_auth_per_minute if is_auth else settings.rate_limit_general_per_minute
        key = f"{host}:{'auth' if is_auth else 'general'}"
        allowed, retry_after = limiter.allow(key, limit=limit, window_seconds=60.0)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please try again shortly."},
                headers={"Retry-After": str(retry_after)},
            )

    try:
        response = await call_next(request)
    except Exception:
        logger.exception("Unhandled error request_id=%s method=%s path=%s", request_id, method, path)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    duration_ms = round((time.perf_counter() - started) * 1000, 1)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    logger.info(
        "request_id=%s method=%s path=%s status=%s duration_ms=%s",
        request_id,
        method,
        path,
        response.status_code,
        duration_ms,
    )
    return response


app.include_router(auth.router)
app.include_router(campaigns.router)
app.include_router(files.router)
app.include_router(review.router)
app.include_router(admin.router)
app.include_router(public.router)


@app.get("/health")
def health() -> dict:
    db_ok = True
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "ok" if db_ok else "unavailable",
        "demo_mode": settings.demo_mode,
        "sandbox_payments": settings.sandbox_payments,
    }
