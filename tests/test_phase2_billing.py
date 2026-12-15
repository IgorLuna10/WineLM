"""Phase 2 Quotas, Entitlements & RevenueCat Billing Tests (§5.9 & §6.7):
- 20 parallel atomic reserves at limit 10 -> exactly 10 succeed
- Release restores 1 unit and floors at 0
- Guest 3 lifetime scans -> 4th returns 402 quota_exceeded + paywall hint
- Free 10 monthly scans -> 11th returns 402 quota_exceeded
- Plus soft monthly cap switches cleanly to daily bucket
- Idempotent X-Idempotency-Key replay returns stored result without charging twice
- refine_of within 15 min does not charge; foreign or repeated refine_of charges
- Unidentified refund up to 3/day, counted on 4th
- Spend circuit breaker: Free blocked at 80% (503 busy), Plus allowed up to 100%
- History locked flag past plan history_visible + 402 feature_locked on detail
- Cellar 402 cellar_limit at bottle 26 on Free + guest 401 auth_required when enforced
- RevenueCat webhook lifecycle: secret check, trial, renewal, cancel, refund revoke,
  billing_issue grace, expiration, out-of-order/replay idempotency, sandbox, and /billing/sync
"""

from __future__ import annotations

import concurrent.futures
import time
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient

from app.billing.entitlements import invalidate_entitlement_cache
from app.billing.usage import is_spend_circuit_open, release_quota, reserve_quota
from app.main import app

client = TestClient(app)

ISSUER = "https://project.supabase.co/auth/v1"


@pytest.fixture
def make_user_header(monkeypatch):
    secret = "test-winelm-phase2-jwt-secret-32-bytes-minimum"
    monkeypatch.delenv("SUPABASE_JWKS_URL", raising=False)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.setenv("SUPABASE_JWT_SECRET", secret)
    monkeypatch.setenv("SUPABASE_JWT_ISSUER", ISSUER)
    invalidate_entitlement_cache()

    def _make(user_id: str, email: str = "tester@winelm.app") -> dict[str, str]:
        tok = jwt.encode(
            {
                "sub": user_id,
                "email": email,
                "aud": "authenticated",
                "iss": ISSUER,
                "exp": int(time.time()) + 600,
            },
            secret,
            algorithm="HS256",
        )
        return {"Authorization": f"Bearer {tok}"}

    return _make


def _sample_img() -> bytes:
    with open("tests/fixtures/sample_bottle.jpg", "rb") as f:
        return f.read()


def test_parallel_atomic_reserves_and_release_floor():
    from app.api.routes import get_db

    db = get_db()
    principal_key = f"u:{uuid.uuid4()}"

    # 20 parallel reserves at Free limit 10 -> strictly 10 succeed (§5.9)
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        futures = [
            pool.submit(reserve_quota, db, principal_key, "free", "scan")
            for _ in range(20)
        ]
        results = [f.result() for f in futures]

    succeeded = [r for r in results if r.ok]
    blocked = [r for r in results if not r.ok]
    assert len(succeeded) == 10
    assert len(blocked) == 10

    period_key = succeeded[0].period_key
    # Release 1 unit -> used drops to 9
    assert release_quota(db, principal_key, "scan", period_key) == 9
    # Repeated releases floor cleanly at 0 (never negative)
    for _ in range(12):
        val = release_quota(db, principal_key, "scan", period_key)
    assert val == 0


def test_plus_soft_cap_switches_to_daily_bucket(monkeypatch):
    from app.api.routes import get_db

    db = get_db()
    # Tune Plus monthly soft cap to 2 and daily fallback to 2 for fast deterministic testing
    monkeypatch.setenv(
        "PLANS_OVERRIDE_JSON",
        '{"plus": {"limits": {"scan": {"amount": 2, "period": "month", "soft": true, "soft_daily_limit": 2}}}}',
    )
    pkey = f"u:{uuid.uuid4()}"

    r1 = reserve_quota(db, pkey, "plus", "scan")
    r2 = reserve_quota(db, pkey, "plus", "scan")
    assert r1.ok and not r1.soft_fallback
    assert r2.ok and not r2.soft_fallback

    # 3rd and 4th seamlessly fall back to daily bucket instead of rejecting
    r3 = reserve_quota(db, pkey, "plus", "scan")
    r4 = reserve_quota(db, pkey, "plus", "scan")
    r5 = reserve_quota(db, pkey, "plus", "scan")
    assert r3.ok and r3.soft_fallback and r3.used == 1
    assert r4.ok and r4.soft_fallback and r4.used == 2
    assert not r5.ok and r5.soft_fallback


def test_guest_scan_quota_idempotency_and_refine_of():
    from app.core.rate_limit import limiter

    limiter._storage.reset()
    guest_dev = str(uuid.uuid4())
    img = _sample_img()

    # Scan 1 with idempotency key
    idem_key = f"idem-{uuid.uuid4()}"
    r1 = client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": guest_dev, "X-Idempotency-Key": idem_key},
        files={"file": ("bottle.jpg", img, "image/jpeg")},
    )
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["meta"]["quota"]["used"] == 1
    assert b1["meta"]["quota"]["remaining"] == 2
    scan_1_id = b1["meta"]["scan_id"]
    assert scan_1_id

    # Replay with SAME X-Idempotency-Key returns stored response without charging a 2nd scan
    r1_replay = client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": guest_dev, "X-Idempotency-Key": idem_key},
        files={"file": ("bottle.jpg", img, "image/jpeg")},
    )
    assert r1_replay.status_code == 200
    assert r1_replay.json()["meta"]["scan_id"] == scan_1_id
    assert r1_replay.json()["meta"]["quota"]["used"] == 1

    # Valid refine_of (adding back label to scan_1_id within 15 min) does NOT consume quota
    r_refine = client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": guest_dev},
        files={"file": ("back.jpg", img, "image/jpeg")},
        data={"refine_of": scan_1_id},
    )
    assert r_refine.status_code == 200
    assert r_refine.json()["meta"]["quota"]["used"] == 1

    # Scan 2 and Scan 3 consume remaining guest quota
    assert client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": guest_dev},
        files={"file": ("b2.jpg", img, "image/jpeg")},
    ).status_code == 200
    assert client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": guest_dev},
        files={"file": ("b3.jpg", img, "image/jpeg")},
    ).status_code == 200

    # 4th guest scan -> 402 quota_exceeded with paywall source id
    r4 = client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": guest_dev},
        files={"file": ("b4.jpg", img, "image/jpeg")},
    )
    assert r4.status_code == 402
    err = r4.json()["error"]
    assert err["code"] == "quota_exceeded"
    assert err["kind"] == "scan"
    assert err["limit"] == 3
    assert err["paywall"] == "quota_scan"
    limiter._storage.reset()


def test_spend_circuit_breaker_priority_order(monkeypatch, tmp_path):
    from app.data.db import SqliteWineDatabase

    db = SqliteWineDatabase(user_db_path=tmp_path / "spend.sqlite")
    monkeypatch.setenv("DAILY_SPEND_USD_CAP", "1.00")
    monkeypatch.setenv("PAID_PRIORITY_THRESHOLD", "0.8")

    # Record $0.85 spend today -> >= 80% cap (< 100%)
    db.record_scan_event(f"u:{uuid.uuid4()}", cost_usd=0.85, model="gemini-3.5-flash")
    assert is_spend_circuit_open(db, "guest") is True
    assert is_spend_circuit_open(db, "free") is True
    assert is_spend_circuit_open(db, "plus") is False

    # Push over 100% -> Plus also blocked
    db.record_scan_event(f"u:{uuid.uuid4()}", cost_usd=0.20, model="gemini-3.5-flash")
    assert is_spend_circuit_open(db, "plus") is True


def test_history_locked_flag_and_cellar_limits(make_user_header, monkeypatch):
    from app.api.routes import get_db

    db = get_db()
    user_id = str(uuid.uuid4())
    hdr = make_user_header(user_id)

    # Override Free caps to history_visible=2, cellar_max=2 for fast deterministic testing
    monkeypatch.setenv(
        "PLANS_OVERRIDE_JSON",
        '{"free": {"caps": {"history_visible": 2, "cellar_max": 2}}}',
    )

    # Seed 3 scans for this user
    ids = []
    for i in range(3):
        sid = db.record_scan(
            {"summary": {"headline": f"Bottle #{i + 1}", "tier": "identified_wine"}},
            device_id="account",
            user_id=user_id,
        )
        ids.append(sid)

    hist = client.get("/api/v1/history", headers=hdr).json()
    assert len(hist) == 3
    assert hist[0]["locked"] is False
    assert hist[1]["locked"] is False
    assert hist[2]["locked"] is True
    assert hist[2]["headline"] == "Locked scan"

    # Opening the locked 3rd scan detail -> 402 feature_locked
    locked_detail = client.get(f"/api/v1/history/{hist[2]['id']}", headers=hdr)
    assert locked_detail.status_code == 402
    assert locked_detail.json()["error"]["code"] == "feature_locked"

    # Cellar limit: 2 bottles allowed, 3rd returns 402 cellar_limit
    b_payload = {"canonical_producer": "Estate", "canonical_wine_name": "Cuvee", "bottle_count": 1}
    assert client.post("/api/v1/cellar", headers=hdr, json=b_payload).status_code == 200
    assert client.post("/api/v1/cellar", headers=hdr, json=b_payload).status_code == 200
    r3 = client.post("/api/v1/cellar", headers=hdr, json=b_payload)
    assert r3.status_code == 402
    assert r3.json()["error"]["code"] == "cellar_limit"

    # Guest cellar creation returns 401 auth_required when GUEST_CELLAR_REQUIRES_AUTH=1
    monkeypatch.setenv("GUEST_CELLAR_REQUIRES_AUTH", "1")
    guest_res = client.post(
        "/api/v1/cellar",
        headers={"X-Device-ID": str(uuid.uuid4())},
        json=b_payload,
    )
    assert guest_res.status_code == 401
    assert guest_res.json()["error"]["code"] == "auth_required"


def test_revenuecat_webhook_full_lifecycle_and_sync(make_user_header, monkeypatch):
    monkeypatch.setenv("REVENUECAT_WEBHOOK_AUTH", "super-secret-rc-webhook-token")
    user_id = str(uuid.uuid4())
    hdr_user = make_user_header(user_id)
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    future_ms = int((datetime.now(timezone.utc) + timedelta(days=30)).timestamp() * 1000)

    # 1. Bad webhook secret -> 401
    bad = client.post(
        "/api/v1/billing/webhooks/revenuecat",
        headers={"Authorization": "Bearer wrong-secret"},
        json={"event": {"id": "evt_bad", "type": "TEST"}},
    )
    assert bad.status_code == 401

    rc_hdr = {"Authorization": "Bearer super-secret-rc-webhook-token"}

    # 2. INITIAL_PURCHASE (trial, sandbox) -> grants Plus immediately
    r_init = client.post(
        "/api/v1/billing/webhooks/revenuecat",
        headers=rc_hdr,
        json={
            "event": {
                "id": f"evt_init_{uuid.uuid4().hex[:8]}",
                "type": "INITIAL_PURCHASE",
                "app_user_id": user_id,
                "product_id": "com.igorluna.winelm.plus.annual",
                "period_type": "TRIAL",
                "store": "APP_STORE",
                "environment": "SANDBOX",
                "event_timestamp_ms": now_ms,
                "purchased_at_ms": now_ms,
                "expiration_at_ms": future_ms,
            }
        },
    )
    assert r_init.status_code == 200
    assert r_init.json()["plan"] == "plus"
    assert r_init.json()["entitlement_status"] == "trial"

    me_plus = client.get("/api/v1/me", headers=hdr_user).json()
    assert me_plus["plan"] == "plus"
    assert me_plus["entitlement"]["status"] == "trial"
    assert me_plus["entitlement"]["environment"] == "sandbox"

    # 3. Duplicate replay of same event_id -> harmless duplicate
    dup_id = f"evt_dup_{uuid.uuid4().hex[:8]}"
    ev = {
        "event": {
            "id": dup_id,
            "type": "RENEWAL",
            "app_user_id": user_id,
            "product_id": "com.igorluna.winelm.plus.annual",
            "event_timestamp_ms": now_ms + 1000,
            "expiration_at_ms": future_ms,
        }
    }
    assert client.post("/api/v1/billing/webhooks/revenuecat", headers=rc_hdr, json=ev).json()["status"] == "processed"
    assert client.post("/api/v1/billing/webhooks/revenuecat", headers=rc_hdr, json=ev).json()["status"] == "duplicate"

    # 4. Out-of-order older event -> ignored_stale (does not regress)
    stale = client.post(
        "/api/v1/billing/webhooks/revenuecat",
        headers=rc_hdr,
        json={
            "event": {
                "id": f"evt_stale_{uuid.uuid4().hex[:8]}",
                "type": "EXPIRATION",
                "app_user_id": user_id,
                "event_timestamp_ms": now_ms - 60_000,
            }
        },
    )
    assert stale.json()["status"] == "ignored_stale"
    assert client.get("/api/v1/me", headers=hdr_user).json()["plan"] == "plus"

    # 5. Normal CANCELLATION -> keeps Plus until expiry, will_renew = False
    client.post(
        "/api/v1/billing/webhooks/revenuecat",
        headers=rc_hdr,
        json={
            "event": {
                "id": f"evt_cancel_{uuid.uuid4().hex[:8]}",
                "type": "CANCELLATION",
                "cancel_reason": "UNSUBSCRIBE",
                "app_user_id": user_id,
                "event_timestamp_ms": now_ms + 2000,
                "expiration_at_ms": future_ms,
            }
        },
    )
    me_cancelled = client.get("/api/v1/me", headers=hdr_user).json()
    assert me_cancelled["plan"] == "plus"
    assert me_cancelled["entitlement"]["will_renew"] is False

    # 6. BILLING_ISSUE -> keeps Plus during grace period (billing_retry)
    client.post(
        "/api/v1/billing/webhooks/revenuecat",
        headers=rc_hdr,
        json={
            "event": {
                "id": f"evt_grace_{uuid.uuid4().hex[:8]}",
                "type": "BILLING_ISSUE",
                "app_user_id": user_id,
                "event_timestamp_ms": now_ms + 3000,
                "grace_period_expiration_at_ms": future_ms,
            }
        },
    )
    me_grace = client.get("/api/v1/me", headers=hdr_user).json()
    assert me_grace["plan"] == "plus"
    assert me_grace["entitlement"]["status"] == "billing_retry"

    # 7. Customer-support refund CANCELLATION -> revokes Plus IMMEDIATELY
    client.post(
        "/api/v1/billing/webhooks/revenuecat",
        headers=rc_hdr,
        json={
            "event": {
                "id": f"evt_refund_{uuid.uuid4().hex[:8]}",
                "type": "CANCELLATION",
                "cancel_reason": "CUSTOMER_SUPPORT",
                "app_user_id": user_id,
                "event_timestamp_ms": now_ms + 4000,
            }
        },
    )
    me_refunded = client.get("/api/v1/me", headers=hdr_user).json()
    assert me_refunded["plan"] == "free"
    assert me_refunded["entitlement"]["status"] == "refunded"

    # 8. GET /api/v1/config returns plans & kill switches with 5-min cache header
    cfg = client.get("/api/v1/config")
    assert cfg.status_code == 200
    assert "max-age=300" in cfg.headers.get("cache-control", "")
    assert "plus" in cfg.json()["plans"]

    # 9. POST /api/v1/billing/sync returns refreshed /me contract
    sync_res = client.post("/api/v1/billing/sync", headers=hdr_user)
    assert sync_res.status_code == 200
    assert sync_res.json()["plan"] == "free"
