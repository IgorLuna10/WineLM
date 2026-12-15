"""Main FastAPI Application Entrypoint."""

import logging
import os
import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.core.errors import AppError, app_error_handler
from app.core.logging import configure_json_logging, hash_principal, make_request_id
from app.core.rate_limit import limiter

logger = configure_json_logging("winelm")
logging.getLogger("httpx").setLevel(logging.WARNING)

# Enforce live Gemini backend in production
if os.getenv("REQUIRE_LIVE_VLM") == "1" and not os.getenv("GEMINI_API_KEY"):
    raise RuntimeError("REQUIRE_LIVE_VLM=1 but GEMINI_API_KEY is not set")

# Optional Sentry initialization without personal data
sentry_dsn = os.getenv("SENTRY_DSN")
if sentry_dsn:
    try:
        import sentry_sdk
        sentry_sdk.init(
            dsn=sentry_dsn,
            send_default_pii=False,
            traces_sample_rate=0.0,
        )
    except Exception:
        pass


app = FastAPI(
    title="WineLM Wine Explanation API",
    description="Factual, hallucination-free wine bottle explanation backend.",
    version="0.2.0",
    docs_url=None if os.getenv("REQUIRE_LIVE_VLM") == "1" else "/docs",
    redoc_url=None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_exception_handler(AppError, app_error_handler)


# Catch-all exception handler to avoid leaking tracebacks or upstream internals
@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("unhandled error on %s", request.url.path)
    return JSONResponse(
        {"detail": "Something went wrong. Please try again."},
        status_code=500,
    )


# Body size rejection middleware: reject oversized uploads before spooling
MAX_TOTAL_UPLOAD_BYTES = int(os.getenv("MAX_TOTAL_UPLOAD_BYTES", str(16 * 1024 * 1024)))


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    request_id = make_request_id(request.headers.get("x-request-id"))
    request.state.request_id = request_id
    started = time.perf_counter()
    response = await call_next(request)
    latency_ms = round((time.perf_counter() - started) * 1000, 1)
    response.headers["X-Request-ID"] = request_id
    principal_hint = request.headers.get("x-device-id")
    logger.info(
        "http_request",
        extra={
            "structured": {
                "event": "http_request",
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "latency_ms": latency_ms,
                "device_hash": hash_principal(principal_hint),
                "has_auth": bool(request.headers.get("authorization")),
            }
        },
    )
    return response


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(self), microphone=(), geolocation=()"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; "
        "font-src 'self'; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )
    return response


@app.middleware("http")
async def reject_large_bodies(request: Request, call_next):
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > MAX_TOTAL_UPLOAD_BYTES + 512 * 1024:
        return JSONResponse({"detail": "Image too large."}, status_code=413)
    return await call_next(request)


# Strict CORS allowlist (exact origins only; localhost enabled only outside production)
allowed_origins_env = os.getenv("ALLOWED_ORIGINS", "")
custom_origins = [o.strip() for o in allowed_origins_env.split(",") if o.strip()]
base_origins = [
    "capacitor://localhost",
    "https://winelm-api.onrender.com",
    *custom_origins,
]
if os.getenv("REQUIRE_LIVE_VLM") != "1":
    base_origins.extend([
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
    ])

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys(base_origins)),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Content-Type",
        "X-Device-ID",
        "Authorization",
        "Idempotency-Key",
        "X-Idempotency-Key",
        "Accept-Language",
        "X-App-Version",
        "If-Match",
    ],
)

# API routes
from app.api.routes import router
from app.auth.routes import auth_router
from app.billing.routes import billing_router
from app.features.routes import features_router
app.include_router(router)
app.include_router(auth_router)
app.include_router(billing_router)
app.include_router(features_router)


@app.get("/healthz", tags=["system"])
def healthz():
    """Lightweight readiness/liveness check for container orchestrators and uptime monitors."""
    return {"ok": True}


# Website pages served directly from FastAPI
WEB = Path(__file__).resolve().parent / "web"


@app.get("/", include_in_schema=False)
def landing():
    return FileResponse(WEB / "index.html")


@app.get("/privacy", include_in_schema=False)
def privacy():
    return FileResponse(WEB / "privacy.html")


@app.get("/terms", include_in_schema=False)
def terms():
    return FileResponse(WEB / "terms.html")


@app.get("/support", include_in_schema=False)
def support():
    return FileResponse(WEB / "support.html")


@app.get("/samples", include_in_schema=False)
def samples():
    return FileResponse(WEB / "samples.html")


@app.get("/favicon.svg", include_in_schema=False)
def favicon():
    return FileResponse(WEB / "favicon.svg", media_type="image/svg+xml")


if (WEB / "assets").exists():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
