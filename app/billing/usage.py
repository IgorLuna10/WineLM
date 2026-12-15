"""Server-authoritative atomic quota reserve/release & spend circuit breaker (§5.2, §5.3, §2.6).

Invariants:
- Zero read-then-write race: uses single atomic SQL upsert `WHERE used < limit`.
- Handles limit == 0 before SQL upsert.
- Plus soft monthly caps automatically fall back to a daily bucket (e.g. 20/day).
- Release decrements floored at 0 (never negative).
- Unidentified refund guard caps refunds at 3/day per principal.
- Spend circuit breaker blocks non-Plus at 80% of DAILY_SPEND_USD_CAP and all at 100%.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple

from app.billing.plans import get_plan_config


@dataclass(frozen=True)
class ReserveResult:
    ok: bool
    kind: str
    plan: str
    used: int
    limit: int
    remaining: int
    period_key: str
    resets_at: Optional[str]
    soft_fallback: bool = False

    def to_quota_dict(self) -> Dict[str, Any]:
        return {
            "plan": self.plan,
            "used": self.used,
            "limit": self.limit,
            "remaining": self.remaining,
            "resets_at": self.resets_at,
            "soft_fallback": self.soft_fallback,
        }


def compute_period(period: str, *, now: Optional[datetime] = None) -> Tuple[str, Optional[str]]:
    """Returns (period_key, resets_at_iso) for 'lifetime', 'month', or 'day' in UTC."""
    ts = now or datetime.now(timezone.utc)
    if period == "lifetime":
        return "lifetime", None
    if period == "month":
        key = ts.strftime("%Y-%m")
        if ts.month == 12:
            nxt = datetime(ts.year + 1, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        else:
            nxt = datetime(ts.year, ts.month + 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        return key, nxt.isoformat()
    # day
    key = ts.strftime("%Y-%m-%d")
    nxt = datetime(ts.year, ts.month, ts.day, 0, 0, 0, tzinfo=timezone.utc) + timedelta(days=1)
    return key, nxt.isoformat()


def reserve_quota(
    db: Any,
    principal_key: str,
    plan: str,
    kind: str = "scan",
    *,
    now: Optional[datetime] = None,
) -> ReserveResult:
    """Atomically reserves 1 unit of quota for (principal_key, kind)."""
    cfg = get_plan_config(plan)
    spec = (cfg.get("limits") or {}).get(kind) or {"amount": 0, "period": "month", "soft": False}
    limit = int(spec.get("amount") or 0)
    period = str(spec.get("period") or "month")
    is_soft = bool(spec.get("soft", False))
    period_key, resets_at = compute_period(period, now=now)

    # §5.2: Handle limit == 0 BEFORE upsert (first-insert skips WHERE)
    if limit <= 0:
        return ReserveResult(
            ok=False,
            kind=kind,
            plan=plan,
            used=0,
            limit=0,
            remaining=0,
            period_key=period_key,
            resets_at=resets_at,
        )

    new_used = db.atomic_increment_usage(principal_key, kind, period_key, limit)
    if new_used is not None:
        return ReserveResult(
            ok=True,
            kind=kind,
            plan=plan,
            used=new_used,
            limit=limit,
            remaining=max(0, limit - new_used),
            period_key=period_key,
            resets_at=resets_at,
            soft_fallback=False,
        )

    # Plus soft cap -> switch to per-day bucket instead of rejecting (§2.2 & §5.2)
    if is_soft and int(spec.get("soft_daily_limit") or 0) > 0:
        daily_limit = int(spec["soft_daily_limit"])
        day_key, day_resets = compute_period("day", now=now)
        day_used = db.atomic_increment_usage(principal_key, kind, day_key, daily_limit)
        if day_used is not None:
            return ReserveResult(
                ok=True,
                kind=kind,
                plan=plan,
                used=day_used,
                limit=daily_limit,
                remaining=max(0, daily_limit - day_used),
                period_key=day_key,
                resets_at=day_resets,
                soft_fallback=True,
            )
        cur_day = db.get_usage_count(principal_key, kind, day_key)
        return ReserveResult(
            ok=False,
            kind=kind,
            plan=plan,
            used=cur_day,
            limit=daily_limit,
            remaining=0,
            period_key=day_key,
            resets_at=day_resets,
            soft_fallback=True,
        )

    current = db.get_usage_count(principal_key, kind, period_key)
    return ReserveResult(
        ok=False,
        kind=kind,
        plan=plan,
        used=current,
        limit=limit,
        remaining=0,
        period_key=period_key,
        resets_at=resets_at,
    )


def release_quota(db: Any, principal_key: str, kind: str, period_key: str) -> int:
    """Releases 1 reserved unit, floored at 0."""
    return db.decrement_usage(principal_key, kind, period_key)


def get_usage_snapshot(
    db: Any,
    principal_key: str,
    plan: str,
    *,
    now: Optional[datetime] = None,
) -> Dict[str, Dict[str, Any]]:
    """Builds the `usage` object for GET /api/v1/me (§5.5)."""
    cfg = get_plan_config(plan)
    limits = cfg.get("limits") or {}
    out: Dict[str, Dict[str, Any]] = {}
    for kind, spec in limits.items():
        amount = int(spec.get("amount") or 0)
        period = str(spec.get("period") or "month")
        period_key, resets_at = compute_period(period, now=now)
        used = db.get_usage_count(principal_key, kind, period_key) if amount > 0 else 0

        if spec.get("soft") and amount > 0 and used >= amount and int(spec.get("soft_daily_limit") or 0) > 0:
            daily_limit = int(spec["soft_daily_limit"])
            day_key, day_resets = compute_period("day", now=now)
            day_used = db.get_usage_count(principal_key, kind, day_key)
            out[kind] = {
                "used": day_used,
                "limit": daily_limit,
                "remaining": max(0, daily_limit - day_used),
                "resets_at": day_resets,
                "soft_fallback": True,
            }
        else:
            out[kind] = {
                "used": used,
                "limit": amount,
                "remaining": max(0, amount - used),
                "resets_at": resets_at,
                "soft_fallback": False,
            }
    return out


def can_refund_unidentified(
    db: Any,
    principal_key: str,
    *,
    max_per_day: int = 3,
    now: Optional[datetime] = None,
) -> bool:
    """Refunds unidentified scans up to 3/day per principal (§2.2 & §5.7)."""
    day_str = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d")
    refunded_today = db.count_unidentified_refunds_today(principal_key, day_str)
    return refunded_today < max_per_day


def is_spend_circuit_open(
    db: Any,
    plan: str,
    *,
    now: Optional[datetime] = None,
) -> bool:
    """Checks DAILY_SPEND_USD_CAP circuit breaker (§2.6).

    At >= 80% (PAID_PRIORITY_THRESHOLD) of daily cap, guests & Free get 503 busy.
    Plus continues until 100%.
    """
    raw_cap = (os.getenv("DAILY_SPEND_USD_CAP") or "").strip()
    if not raw_cap:
        return False
    try:
        cap_usd = float(raw_cap)
    except ValueError:
        return False
    if cap_usd <= 0:
        return False

    try:
        threshold = float(os.getenv("PAID_PRIORITY_THRESHOLD", "0.8"))
    except ValueError:
        threshold = 0.8

    day_str = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d")
    today_spend = db.get_today_spend_usd(day_str)
    if today_spend >= cap_usd:
        return True
    if plan != "plus" and today_spend >= cap_usd * threshold:
        return True
    return False
