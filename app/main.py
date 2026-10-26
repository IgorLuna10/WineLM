"""Main FastAPI Application Entrypoint."""

import logging
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

logger = logging.getLogger("winelm")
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


def client_ip(request: Request) -> str:
    """Uses Fly-Client-IP header if present to avoid proxy rate-limit sharing."""
    return request.headers.get("fly-client-ip") or get_remote_address(request)


limiter = Limiter(key_func=client_ip)

app = FastAPI(
    title="WineLM Wine Explanation API",
    description="Factual, hallucination-free wine bottle explanation backend.",
    version="0.2.0",
    docs_url=None if os.getenv("REQUIRE_LIVE_VLM") == "1" else "/docs",
    redoc_url=None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


# Catch-all exception handler to avoid leaking tracebacks or upstream internals
@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("unhandled error on %s", request.url.path)
    return JSONResponse(
        {"detail": "Something went wrong. Please try again."},
        status_code=500,
    )


# Body size rejection middleware: reject oversized uploads before spooling
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(8 * 1024 * 1024)))


@app.middleware("http")
async def reject_large_bodies(request: Request, call_next):
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > MAX_UPLOAD_BYTES + 512 * 1024:
        return JSONResponse({"detail": "Image too large."}, status_code=413)
    return await call_next(request)


# CORS configuration restricted to mobile app and dev servers
app.add_middleware(
    CORSMiddleware,
    allow_origins=["capacitor://localhost", "http://localhost:5173", "http://localhost:3000"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)

# API routes
from app.api.routes import router
app.include_router(router)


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


@app.get("/support", include_in_schema=False)
def support():
    return FileResponse(WEB / "support.html")


if (WEB / "assets").exists():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
