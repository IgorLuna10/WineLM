"""Unified structured API error envelope (§5.4).

Returns JSON:
    { "error": { "code": "...", "message": "...", ...extras } }
"""

from __future__ import annotations

from typing import Any, Dict
from fastapi import Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Domain/HTTP error rendered using the unified v2 error envelope."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        **extras: Any,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.extras: Dict[str, Any] = {k: v for k, v in extras.items() if v is not None}

    def to_payload(self) -> Dict[str, Any]:
        body: Dict[str, Any] = {
            "code": self.code,
            "message": self.message,
        }
        body.update(self.extras)
        return {"error": body}


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content=exc.to_payload())
