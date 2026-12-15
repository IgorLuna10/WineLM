#!/usr/bin/env python3
"""Lightweight synthetic health & config probe for WineLM API (§12).

Usage:
  python scripts/synthetic_check.py --base-url https://winelm-api.onrender.com
"""

from __future__ import annotations

import argparse
import sys
import urllib.error
import urllib.request
import json


def check_endpoint(url: str, expect_json_key: str | None = None) -> tuple[bool, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "WineLM-SyntheticCheck/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            if resp.status != 200:
                return False, f"HTTP {resp.status}"
            if expect_json_key:
                data = json.loads(body)
                if expect_json_key not in data:
                    return False, f"Missing JSON key '{expect_json_key}'"
            return True, f"HTTP 200 (req_id={resp.headers.get('X-Request-ID', '-')})"
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return False, str(exc)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run WineLM synthetic readiness checks.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="API base URL")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")

    checks = [
        ("healthz", f"{base}/healthz", "ok"),
        ("config", f"{base}/api/v1/config", "plans"),
        ("landing", f"{base}/", None),
        ("privacy", f"{base}/privacy", None),
        ("terms", f"{base}/terms", None),
        ("support", f"{base}/support", None),
    ]

    failed = 0
    for name, url, key in checks:
        ok, detail = check_endpoint(url, key)
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {name:10s} {url} -> {detail}")
        if not ok:
            failed += 1

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
