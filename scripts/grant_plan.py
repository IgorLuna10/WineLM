#!/usr/bin/env python3
"""Grant or revoke WineLM Plus entitlement for testers, press, or support (§5.8).

Usage:
    python scripts/grant_plan.py <user_id> plus --days 30
    python scripts/grant_plan.py <user_id> free
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.billing.entitlements import invalidate_entitlement_cache
from app.data.db import SqliteWineDatabase


def main() -> int:
    parser = argparse.ArgumentParser(description="Grant or revoke WineLM Plus for a user_id")
    parser.add_argument("user_id", help="Supabase user UUID")
    parser.add_argument("plan", choices=["plus", "free"], help="Target plan")
    parser.add_argument("--days", type=int, default=30, help="Duration in days for plus grant (default: 30)")
    args = parser.parse_args()

    db = SqliteWineDatabase()
    now = datetime.now(timezone.utc)
    if args.plan == "plus":
        expires = (now + timedelta(days=max(1, args.days))).isoformat()
        row = db.upsert_entitlement(
            args.user_id,
            {
                "plan": "plus",
                "status": "active",
                "product_id": "admin_grant",
                "period_type": "promotional",
                "store": "promotional",
                "environment": "production",
                "purchased_at": now.isoformat(),
                "expires_at": expires,
                "grace_until": None,
                "will_renew": False,
            },
        )
        print(f"[✓] Granted Plus to {args.user_id} until {row.get('expires_at')}")
    else:
        db.upsert_entitlement(
            args.user_id,
            {
                "plan": "free",
                "status": "expired",
                "expires_at": now.isoformat(),
                "grace_until": None,
                "will_renew": False,
            },
        )
        print(f"[✓] Revoked Plus for {args.user_id} (now free)")

    invalidate_entitlement_cache(args.user_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
