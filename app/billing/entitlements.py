"""Entitlement resolution & in-process TTL cache (§3.4 & §6.5).

Rule (server time only):
    plan = "plus" iff status in (active, trial, grace, billing_retry)
                  AND (expires_at > now OR grace_until > now)
    else "free".
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, Literal, Optional, Tuple

ENTITLEMENT_CACHE_TTL_S = 45.0
ACTIVE_STATUSES = {"active", "trial", "grace", "billing_retry"}

# user_id -> (expires_monotonic, plan, entitlement_summary)
_cache: Dict[str, Tuple[float, Literal["free", "plus"], Optional[Dict[str, Any]]]] = {}


def _parse_dt(val: Any) -> Optional[datetime]:
    if not val:
        return None
    if isinstance(val, datetime):
        return val if val.tzinfo else val.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(val).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def compute_effective_plan(
    entitlement: Optional[Dict[str, Any]],
    *,
    now: Optional[datetime] = None,
) -> Literal["free", "plus"]:
    """Evaluates whether an entitlement row currently grants WineLM Plus."""
    if not entitlement:
        return "free"
    status = str(entitlement.get("status") or "").lower()
    if status not in ACTIVE_STATUSES:
        return "free"

    ts = now or datetime.now(timezone.utc)
    expires_at = _parse_dt(entitlement.get("expires_at"))
    grace_until = _parse_dt(entitlement.get("grace_until"))

    if expires_at and expires_at > ts:
        return "plus"
    if grace_until and grace_until > ts:
        return "plus"
    return "free"


def format_entitlement_summary(entitlement: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not entitlement:
        return None
    return {
        "status": entitlement.get("status"),
        "expires_at": entitlement.get("expires_at"),
        "grace_until": entitlement.get("grace_until"),
        "will_renew": bool(entitlement.get("will_renew", False)),
        "product_id": entitlement.get("product_id"),
        "store": entitlement.get("store"),
        "environment": entitlement.get("environment"),
    }


def resolve_user_entitlement(
    db: Any,
    user_id: str,
    *,
    bypass_cache: bool = False,
) -> Tuple[Literal["free", "plus"], Optional[Dict[str, Any]]]:
    """Returns (effective_plan, entitlement_summary) using a 45s in-process cache."""
    now_mono = time.monotonic()
    if not bypass_cache:
        cached = _cache.get(user_id)
        if cached and cached[0] > now_mono:
            return cached[1], cached[2]

    row = db.get_entitlement(user_id)
    plan = compute_effective_plan(row)
    summary = format_entitlement_summary(row)
    _cache[user_id] = (now_mono + ENTITLEMENT_CACHE_TTL_S, plan, summary)
    return plan, summary


def invalidate_entitlement_cache(user_id: Optional[str] = None) -> None:
    """Invalidates cached entitlement for one user (or all users when user_id is None)."""
    if user_id is None:
        _cache.clear()
    else:
        _cache.pop(user_id, None)
