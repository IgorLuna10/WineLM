"""Billing & Remote Config API Routes (Phase 2, §5.1, §6.5, §9).

Endpoints:
- GET  /api/v1/config                        — Remote config, plan summary & kill switches (cache 5 min)
- POST /api/v1/billing/sync                  — Reconcile user entitlement with RevenueCat (6/min, returns /me)
- POST /api/v1/billing/webhooks/revenuecat   — RevenueCat webhook receiver (shared secret, 256 KB max)
"""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, Header, Request, Response

from app.auth.deps import Principal, require_user
from app.auth.routes import build_me_response
from app.billing.entitlements import resolve_user_entitlement
from app.billing.plans import get_feature_flags, get_plans
from app.billing.revenuecat import (
    MAX_WEBHOOK_BYTES,
    process_revenuecat_webhook,
    sync_subscriber_from_revenuecat,
    verify_webhook_secret,
)
from app.core.errors import AppError
from app.core.rate_limit import limiter
from app.data.db import SqliteWineDatabase

logger = logging.getLogger(__name__)
billing_router = APIRouter()


def _get_db() -> SqliteWineDatabase:
    from app.api.routes import get_db
    return get_db()


@billing_router.get("/api/v1/config", tags=["billing"])
def get_remote_config(response: Response):
    """Returns client runtime flags, kill switches, and public plan limits (5-minute cache)."""
    response.headers["Cache-Control"] = "public, max-age=300"
    flags = get_feature_flags()
    plans = get_plans()
    return {
        "flags": flags,
        "plans": {
            name: {
                "limits": {
                    k: {"amount": v["amount"], "period": v["period"], "soft": bool(v.get("soft", False))}
                    for k, v in (cfg.get("limits") or {}).items()
                },
                "caps": cfg.get("caps") or {},
                "features": cfg.get("features") or {},
            }
            for name, cfg in plans.items()
        },
    }


@billing_router.post("/api/v1/billing/sync", tags=["billing"])
@limiter.limit("6/minute")
async def sync_billing(
    request: Request,
    principal: Principal = Depends(require_user),
    db: SqliteWineDatabase = Depends(_get_db),
):
    """Reconciles subscription status directly with RevenueCat and returns refreshed /me payload."""
    try:
        await sync_subscriber_from_revenuecat(db, principal.user_id)  # type: ignore[arg-type]
    except Exception:
        logger.exception("RevenueCat REST sync failed")
        raise AppError(502, "billing_sync_failed", "Could not verify purchase status. Try again shortly.")

    eff_plan, ent_summary = resolve_user_entitlement(db, principal.user_id, bypass_cache=True)  # type: ignore[arg-type]
    updated_principal = Principal(
        kind="user",
        id=principal.id,
        device_id=principal.device_id,
        user_id=principal.user_id,
        email=principal.email,
        plan=eff_plan,
        entitlement=ent_summary,
    )
    return build_me_response(updated_principal, db)


@billing_router.post("/api/v1/billing/webhooks/revenuecat", tags=["billing"])
async def revenuecat_webhook(
    request: Request,
    authorization: str | None = Header(default=None),
    db: SqliteWineDatabase = Depends(_get_db),
):
    """Receives RevenueCat subscription lifecycle webhooks (§6.5)."""
    if not verify_webhook_secret(authorization):
        raise AppError(401, "invalid_webhook_secret", "Invalid webhook authorization header.")

    body = await request.body()
    if len(body) > MAX_WEBHOOK_BYTES:
        raise AppError(413, "payload_too_large", "Webhook body exceeds 256 KB limit.")

    try:
        payload = json.loads(body.decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("Payload must be a JSON object")
    except Exception:
        raise AppError(400, "invalid_json", "Invalid webhook JSON body.")

    return process_revenuecat_webhook(db, payload)
