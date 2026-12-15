#!/usr/bin/env python3
"""Reset usage quota counter for a principal (§5.8).

Usage:
    python scripts/reset_quota.py u:<user-uuid> scan
    python scripts/reset_quota.py d:<device-uuid> scan --period lifetime
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.data.db import SqliteWineDatabase


def main() -> int:
    parser = argparse.ArgumentParser(description="Reset usage counter for a principal")
    parser.add_argument("principal_key", help="Principal key (e.g. u:<uuid> or d:<uuid>)")
    parser.add_argument("kind", default="scan", nargs="?", help="Quota kind (default: scan)")
    parser.add_argument("--period", default=None, help="Optional specific period_key (e.g. lifetime or YYYY-MM)")
    args = parser.parse_args()

    db = SqliteWineDatabase()
    removed = db.reset_usage_counter(args.principal_key, args.kind, args.period)
    print(f"[✓] Reset {removed} counter row(s) for {args.principal_key} ({args.kind})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
