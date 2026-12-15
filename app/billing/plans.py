"""Config-driven plan definitions, caps, features, and kill switches (§2.1 & §5.1).

All limits live here and can be overridden without a redeploy via PLANS_OVERRIDE_JSON.
"""

from __future__ import annotations

import copy
import json
import logging
import os
from typing import Any, Dict, Literal

logger = logging.getLogger(__name__)

PlanName = Literal["guest", "free", "plus"]

DEFAULT_PLANS: Dict[str, Dict[str, Any]] = {
    "guest": {
        "limits": {
            "scan": {"amount": 3, "period": "lifetime", "soft": False},
            "tonight": {"amount": 0, "period": "month", "soft": False},
            "pairing": {"amount": 0, "period": "month", "soft": False},
            "wine_list": {"amount": 0, "period": "lifetime", "soft": False},
            "chat": {"amount": 0, "period": "day", "soft": False},
        },
        "caps": {
            "history_visible": 3,
            "cellar_max": 0,
            "reminders_max": 0,
            "note_chars": 0,
        },
        "features": {
            "photos": "none",
            "journal": "none",
            "insights": "none",
            "export": "none",
            "widgets": False,
            "sync": False,
        },
    },
    "free": {
        "limits": {
            "scan": {"amount": 10, "period": "month", "soft": False},
            "tonight": {"amount": 3, "period": "month", "soft": False},
            "pairing": {"amount": 3, "period": "month", "soft": False},
            "wine_list": {"amount": 1, "period": "lifetime", "soft": False},
            "chat": {"amount": 0, "period": "day", "soft": False},
        },
        "caps": {
            "history_visible": 25,
            "cellar_max": 25,
            "reminders_max": 3,
            "note_chars": 280,
        },
        "features": {
            "photos": "thumb",
            "journal": "basic",
            "insights": "counts",
            "export": "json",
            "widgets": False,
            "sync": True,
        },
    },
    "plus": {
        "limits": {
            "scan": {"amount": 300, "period": "month", "soft": True, "soft_daily_limit": 20},
            "tonight": {"amount": 500, "period": "month", "soft": True, "soft_daily_limit": 30},
            "pairing": {"amount": 500, "period": "month", "soft": True, "soft_daily_limit": 30},
            "wine_list": {"amount": 20, "period": "month", "soft": False},
            "chat": {"amount": 30, "period": "day", "soft": False},
        },
        "caps": {
            "history_visible": 100_000,
            "cellar_max": 2_000,
            "reminders_max": 500,
            "note_chars": 2_000,
        },
        "features": {
            "photos": "full",
            "journal": "full",
            "insights": "full",
            "export": "csv_pdf",
            "widgets": True,
            "sync": True,
        },
    },
}


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def get_plans() -> Dict[str, Dict[str, Any]]:
    """Returns effective plan table merged with optional PLANS_OVERRIDE_JSON env var."""
    raw = (os.getenv("PLANS_OVERRIDE_JSON") or "").strip()
    if not raw:
        return copy.deepcopy(DEFAULT_PLANS)
    try:
        override = json.loads(raw)
        if isinstance(override, dict):
            return _deep_merge(DEFAULT_PLANS, override)
    except Exception:
        logger.warning("Invalid PLANS_OVERRIDE_JSON; falling back to defaults.")
    return copy.deepcopy(DEFAULT_PLANS)


def get_plan_config(plan: str) -> Dict[str, Any]:
    plans = get_plans()
    return plans.get(plan) or plans["guest"]


def get_feature_flags() -> Dict[str, Any]:
    """Kill switches and client runtime flags exposed on GET /config and GET /me (§5.1)."""
    paywall_raw = (os.getenv("PAYWALL_ENABLED") or "1").strip().lower()
    scans_raw = (os.getenv("SCANS_ENABLED") or "1").strip().lower()
    return {
        "paywall_enabled": paywall_raw not in ("0", "false", "no", "off"),
        "scans_enabled": scans_raw not in ("0", "false", "no", "off"),
        "min_app_version": (os.getenv("MIN_APP_VERSION") or "1.0.0").strip(),
        "paywall_variant": (os.getenv("PAYWALL_VARIANT") or "default").strip(),
    }


def guest_cellar_requires_auth() -> bool:
    """Controls whether guest POST /cellar triggers 401 auth_required (§2.1 / §3.2).

    Enabled automatically when GUEST_CELLAR_REQUIRES_AUTH=1 or SUPABASE_URL is configured.
    """
    explicit = (os.getenv("GUEST_CELLAR_REQUIRES_AUTH") or "").strip().lower()
    if explicit in ("1", "true", "yes", "on"):
        return True
    if explicit in ("0", "false", "no", "off"):
        return False
    return bool((os.getenv("SUPABASE_URL") or "").strip())
