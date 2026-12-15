"""RevenueCat Webhook Processor & Subscriber REST Reconciliation (§6.5).

Handles:
- Constant-time shared-secret verification
- Idempotency via `billing_events.event_id`
- Out-of-order protection via `last_event_at`
- Anonymous ID filtering (`$RCAnonymousID:`)
- All 10 RevenueCat webhook event types including immediate refund revocation
- Sandbox environment tracking (grants access for App Review, flagged for analytics)
- Direct REST reconciliation (`POST /api/v1/billing/sync`)
"""

from __future__ import annotations

import hmac
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import httpx

from app.billing.entitlements import compute_effective_plan, invalidate_entitlement_cache

logger = logging.getLogger(__name__)

REVENUECAT_API_BASE = "https://api.revenuecat.com/v1"
MAX_WEBHOOK_BYTES = 256 * 1024  # 256 KB (§6.5)


def verify_webhook_secret(authorization: Optional[str], expected_secret: Optional[str] = None) -> bool:
    """Constant-time verification of the RevenueCat webhook Authorization header."""
    secret = expected_secret if expected_secret is not None else (os.getenv("REVENUECAT_WEBHOOK_AUTH") or "").strip()
    if not secret or not authorization:
        return False
    provided = authorization.strip()
    if provided.lower().startswith("bearer "):
        provided_token = provided[7:].strip()
    else:
        provided_token = provided
    secret_token = secret[7:].strip() if secret.lower().startswith("bearer ") else secret
    return hmac.compare_digest(provided_token.encode("utf-8"), secret_token.encode("utf-8"))


def _ms_to_iso(ms: Any) -> Optional[str]:
    if ms is None:
        return None
    try:
        dt = datetime.fromtimestamp(float(ms) / 1000.0, tz=timezone.utc)
        return dt.isoformat()
    except Exception:
        return None


def _parse_iso(val: Any) -> Optional[datetime]:
    if not val:
        return None
    if isinstance(val, datetime):
        return val if val.tzinfo else val.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(val).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _is_anonymous(user_id: Optional[str]) -> bool:
    return not user_id or str(user_id).startswith("$RCAnonymousID:")


def process_revenuecat_webhook(db: Any, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Processes a RevenueCat webhook payload idempotently and updates entitlements."""
    event = payload.get("event") if isinstance(payload.get("event"), dict) else payload
    event_id = str(event.get("id") or "").strip()
    event_type = str(event.get("type") or "").upper().strip()
    env_raw = str(event.get("environment") or "PRODUCTION").lower()
    environment = "sandbox" if env_raw == "sandbox" else "production"
    user_id = event.get("app_user_id")
    event_at_iso = _ms_to_iso(event.get("event_timestamp_ms")) or datetime.now(timezone.utc).isoformat()

    if not event_id or not event_type:
        return {"status": "ignored", "reason": "missing_event_id_or_type"}

    # Atomic idempotency guard
    inserted = db.record_billing_event(
        event_id=event_id,
        user_id=str(user_id) if user_id else None,
        event_type=event_type,
        environment=environment,
        payload=payload,
    )
    if not inserted:
        return {"status": "duplicate", "event_id": event_id}

    try:
        if event_type in ("TEST", "NON_RENEWING_PURCHASE"):
            db.mark_billing_event_processed(event_id)
            return {"status": "logged", "type": event_type}

        if event_type == "TRANSFER":
            transferred_from = [u for u in (event.get("transferred_from") or []) if not _is_anonymous(u)]
            transferred_to = [u for u in (event.get("transferred_to") or []) if not _is_anonymous(u)]
            if transferred_from and transferred_to:
                src_uid = str(transferred_from[0])
                dst_uid = str(transferred_to[0])
                src_ent = db.get_entitlement(src_uid)
                if src_ent:
                    db.upsert_entitlement(
                        dst_uid,
                        {
                            **src_ent,
                            "last_event_id": event_id,
                            "last_event_at": event_at_iso,
                        },
                    )
                    db.upsert_entitlement(
                        src_uid,
                        {
                            **src_ent,
                            "plan": "free",
                            "status": "expired",
                            "expires_at": datetime.now(timezone.utc).isoformat(),
                            "grace_until": None,
                            "will_renew": False,
                            "last_event_id": event_id,
                            "last_event_at": event_at_iso,
                        },
                    )
                    invalidate_entitlement_cache(src_uid)
                    invalidate_entitlement_cache(dst_uid)
            db.mark_billing_event_processed(event_id)
            return {"status": "processed", "type": "TRANSFER"}

        if _is_anonymous(user_id):
            logger.info("Ignoring RevenueCat webhook %s for anonymous user", event_type)
            db.mark_billing_event_processed(event_id)
            return {"status": "ignored_anonymous", "event_id": event_id}

        uid = str(user_id)
        existing = db.get_entitlement(uid)

        # Out-of-order guard (§6.5): ignore events older than last_event_at
        if existing and existing.get("last_event_at"):
            prev_dt = _parse_iso(existing["last_event_at"])
            curr_dt = _parse_iso(event_at_iso)
            if prev_dt and curr_dt and curr_dt < prev_dt:
                db.mark_billing_event_processed(event_id)
                return {"status": "ignored_stale", "event_id": event_id}

        expires_at = _ms_to_iso(event.get("expiration_at_ms"))
        purchased_at = _ms_to_iso(event.get("purchased_at_ms"))
        grace_until = _ms_to_iso(event.get("grace_period_expiration_at_ms"))
        product_id = event.get("new_product_id") or event.get("product_id")
        period_type = str(event.get("period_type") or "NORMAL").lower()
        store = str(event.get("store") or "APP_STORE").lower()
        original_txn_id = event.get("original_transaction_id")
        cancel_reason = str(event.get("cancel_reason") or "").upper()

        update: Dict[str, Any] = {
            "product_id": product_id or (existing or {}).get("product_id"),
            "period_type": period_type or (existing or {}).get("period_type"),
            "store": store,
            "environment": environment,
            "original_txn_id": original_txn_id or (existing or {}).get("original_txn_id"),
            "purchased_at": purchased_at or (existing or {}).get("purchased_at"),
            "expires_at": expires_at if expires_at is not None else (existing or {}).get("expires_at"),
            "grace_until": grace_until,
            "will_renew": bool((existing or {}).get("will_renew", False)),
            "last_event_id": event_id,
            "last_event_at": event_at_iso,
        }

        if event_type == "INITIAL_PURCHASE":
            update["status"] = "trial" if period_type == "trial" else "active"
            update["will_renew"] = True
        elif event_type == "RENEWAL":
            update["status"] = "active"
            update["will_renew"] = True
            update["grace_until"] = None
        elif event_type == "PRODUCT_CHANGE":
            update["status"] = (existing or {}).get("status") or "active"
            update["will_renew"] = True
        elif event_type == "CANCELLATION":
            update["will_renew"] = False
            if cancel_reason == "CUSTOMER_SUPPORT":
                # Immediate refund revocation (§6.5)
                update["status"] = "refunded"
                update["expires_at"] = datetime.now(timezone.utc).isoformat()
                update["grace_until"] = None
            else:
                update["status"] = (existing or {}).get("status") or "active"
        elif event_type == "UNCANCELLATION":
            update["status"] = (existing or {}).get("status") or "active"
            update["will_renew"] = True
        elif event_type == "BILLING_ISSUE":
            update["status"] = "billing_retry"
            if not update["grace_until"]:
                update["grace_until"] = (datetime.now(timezone.utc) + timedelta(days=16)).isoformat()
        elif event_type == "EXPIRATION":
            update["status"] = "expired"
            update["will_renew"] = False
            update["grace_until"] = None
        else:
            update["status"] = (existing or {}).get("status") or "expired"

        update["plan"] = compute_effective_plan(update)
        db.upsert_entitlement(uid, update)
        invalidate_entitlement_cache(uid)
        db.mark_billing_event_processed(event_id)
        return {"status": "processed", "event_id": event_id, "plan": update["plan"], "entitlement_status": update["status"]}
    except Exception as exc:
        logger.exception("Error processing RevenueCat webhook %s", event_id)
        db.mark_billing_event_processed(event_id, error=str(exc)[:500])
        return {"status": "error_logged", "event_id": event_id}


async def sync_subscriber_from_revenuecat(
    db: Any,
    user_id: str,
    *,
    secret_key: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Reconciles a user's `plus` entitlement directly against RevenueCat REST API (§6.5)."""
    api_key = secret_key if secret_key is not None else (os.getenv("REVENUECAT_SECRET_KEY") or "").strip()
    if not api_key:
        logger.info("REVENUECAT_SECRET_KEY not configured; returning local entitlement for sync.")
        return db.get_entitlement(user_id)

    url = f"{REVENUECAT_API_BASE}/subscribers/{user_id}"
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Accept": "application/json",
            },
        )
    if resp.status_code == 404:
        return db.get_entitlement(user_id)
    resp.raise_for_status()

    data = resp.json()
    subscriber = data.get("subscriber") or {}
    plus_ent = (subscriber.get("entitlements") or {}).get("plus")
    subs = subscriber.get("subscriptions") or {}

    if not plus_ent:
        row = db.upsert_entitlement(
            user_id,
            {
                "plan": "free",
                "status": "expired",
                "expires_at": None,
                "grace_until": None,
                "will_renew": False,
            },
        )
        invalidate_entitlement_cache(user_id)
        return row

    product_id = plus_ent.get("product_identifier")
    sub_info = subs.get(product_id) or {}
    expires_at = plus_ent.get("expires_date")
    grace_until = plus_ent.get("grace_period_expires_date")
    purchased_at = plus_ent.get("purchase_date")
    period_type = str(sub_info.get("period_type") or "normal").lower()
    store = str(sub_info.get("store") or "app_store").lower()
    is_sandbox = bool(sub_info.get("is_sandbox", False))
    unsubscribe_detected = bool(sub_info.get("unsubscribe_detected_at"))
    billing_issue_detected = bool(sub_info.get("billing_issues_detected_at"))
    refunded_at = sub_info.get("refunded_at")

    if refunded_at:
        status = "refunded"
    elif billing_issue_detected:
        status = "billing_retry"
    elif period_type == "trial":
        status = "trial"
    else:
        status = "active"

    record = {
        "status": status,
        "product_id": product_id,
        "period_type": period_type,
        "store": store,
        "environment": "sandbox" if is_sandbox else "production",
        "purchased_at": purchased_at,
        "expires_at": expires_at,
        "grace_until": grace_until,
        "will_renew": not unsubscribe_detected and status not in ("refunded", "expired"),
    }
    record["plan"] = compute_effective_plan(record)
    if record["plan"] == "free" and status not in ("refunded",):
        record["status"] = "expired"

    row = db.upsert_entitlement(user_id, record)
    invalidate_entitlement_cache(user_id)
    return row
