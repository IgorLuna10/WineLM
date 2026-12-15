"""Structured JSON request logging and PII-safe helpers (§12 & §11.2)."""

from __future__ import annotations

import hashlib
import json
import logging
import time
import uuid
from typing import Any


def hash_principal(raw: str | None) -> str | None:
    """Return a short non-reversible hash for log correlation (never raw email/UUID)."""
    if not raw:
        return None
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


class JsonLogFormatter(logging.Formatter):
    """Formats log records as single-line JSON for Render / log aggregators."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(record.created)),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        extra_fields = getattr(record, "structured", None)
        if isinstance(extra_fields, dict):
            payload.update(extra_fields)
        if record.exc_info:
            payload["exc_type"] = record.exc_info[0].__name__ if record.exc_info[0] else "Exception"
        return json.dumps(payload, separators=(",", ":"), default=str)


def configure_json_logging(logger_name: str = "winelm") -> logging.Logger:
    """Configure a structured JSON logger without duplicating handlers."""
    log = logging.getLogger(logger_name)
    if not any(isinstance(h.formatter, JsonLogFormatter) for h in log.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(JsonLogFormatter())
        log.addHandler(handler)
        log.setLevel(logging.INFO)
        log.propagate = False
    return log


def make_request_id(incoming: str | None = None) -> str:
    """Reuse a safe short caller request ID or mint a fresh UUIDv4 hex."""
    if incoming:
        cleaned = "".join(ch for ch in incoming.strip() if ch.isalnum() or ch in "-_")[:48]
        if cleaned:
            return cleaned
    return uuid.uuid4().hex[:16]
