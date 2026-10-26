"""Main FastAPI Application Entrypoint."""

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

# Optional Sentry initialization
sentry_dsn = os.getenv("SENTRY_DSN")
if sentry_dsn:
    try:
        import sentry_sdk
        sentry_sdk.init(
            dsn=sentry_dsn,
            traces_sample_rate=0.2,
        )
    except Exception:
        pass

# Rate limiter based on client IP
limiter = Limiter(key_func=get_remote_address)

app = FastAPI(
    title="WineLM Wine Explanation API",
    description="Factual, hallucination-free wine bottle explanation backend.",
    version="0.2.0",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS configuration restricted to mobile app and dev servers
app.add_middleware(
    CORSMiddleware,
    allow_origins=["capacitor://localhost", "http://localhost:5173", "http://localhost:3000"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)

from app.api.routes import router
app.include_router(router)


@app.get("/healthz", tags=["system"])
def healthz():
    """Lightweight readiness/liveness check for container orchestrators and uptime monitors."""
    return {"ok": True}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
