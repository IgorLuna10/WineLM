#!/usr/bin/env python3
"""Usage & Scan Cost Report CLI (§5.8 / §2.6).

Reads `scan_events` from Postgres (when DATABASE_URL is set) or local SQLite
and prints daily scan counts, unidentified rates, escalation counts, token totals,
average latency, and total/average USD spend.

Usage:
    python scripts/usage_report.py --days 14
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
    parser = argparse.ArgumentParser(description="WineLM per-day scan & cost report")
    parser.add_argument("--days", type=int, default=30, help="Lookback window in days (default: 30)")
    args = parser.parse_args()

    db = SqliteWineDatabase()
    rows = db.get_scan_events_summary(days=args.days)
    if not rows:
        print(f"No scan_events recorded in the last {args.days} days.")
        return 0

    header = (
        f"{'Day':<12} {'Model':<24} {'Scans':>6} {'Unid':>5} {'Esc':>4} "
        f"{'Avg ms':>8} {'Tokens (in/out)':>18} {'Cost USD':>11}"
    )
    print(header)
    print("-" * len(header))

    total_scans = 0
    total_cost = 0.0
    for r in rows:
        scans = int(r.get("scans") or 0)
        unid = int(r.get("unidentified_scans") or 0)
        esc = int(r.get("escalated_scans") or 0)
        avg_ms = float(r.get("avg_latency_ms") or 0.0)
        in_tok = int(r.get("total_prompt_tokens") or 0)
        out_tok = int(r.get("total_output_tokens") or 0)
        cost = float(r.get("total_cost_usd") or 0.0)
        total_scans += scans
        total_cost += cost
        print(
            f"{str(r.get('day', '')):<12} {str(r.get('model', 'unknown')):<24} "
            f"{scans:>6} {unid:>5} {esc:>4} {avg_ms:>8.1f} "
            f"{f'{in_tok}/{out_tok}':>18} ${cost:>10.6f}"
        )

    avg_cost = (total_cost / total_scans) if total_scans else 0.0
    print("-" * len(header))
    print(f"Total scans: {total_scans} | Total cost: ${total_cost:.6f} | Avg/scan: ${avg_cost:.6f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
