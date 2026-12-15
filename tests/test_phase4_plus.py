"""Phase 4 Plus Value Features Tests (F04, F05, F08, F09):
- F04: Cellar v2 extended fields (profile_json, purchase metadata, rating, remind) + If-Match rev 409 conflict
- F05: Signed photo upload URL plan gating (Free thumb only -> 402 for full; Plus allows front/back), 3 MB cap, MIME check
- F08: Golden dish -> wine cases (steak -> tannic red, oysters -> crisp white/sparkling, spicy -> off-dry white/rose),
       Free 3/month quota + teaser lock on ranks #2/#3, Plus unlocks all 3
- F09: Dish -> wine styles fallback (source="any" or empty cellar), never returns specific brands
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient

from app.billing.entitlements import invalidate_entitlement_cache
from app.features.tonight import recommend_for_tonight
from app.main import app

client = TestClient(app)
ISSUER = "https://project.supabase.co/auth/v1"


@pytest.fixture
def make_user_header(monkeypatch):
    secret = "test-winelm-phase4-jwt-secret-32-bytes-minimum"
    monkeypatch.delenv("SUPABASE_JWKS_URL", raising=False)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.setenv("SUPABASE_JWT_SECRET", secret)
    monkeypatch.setenv("SUPABASE_JWT_ISSUER", ISSUER)
    invalidate_entitlement_cache()

    def _make(user_id: str, email: str = "sommelier@winelm.app") -> dict[str, str]:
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


def test_f04_cellar_v2_fields_and_if_match_rev_conflict(make_user_header):
    uid = str(uuid.uuid4())
    hdr = make_user_header(uid)

    create_res = client.post(
        "/api/v1/cellar",
        headers=hdr,
        json={
            "canonical_producer": "Château Lynch-Bages",
            "canonical_wine_name": "Pauillac",
            "vintage": 2018,
            "wine_type": "red",
            "bottle_count": 2,
            "purchase_price": 125.0,
            "purchase_currency": "EUR",
            "purchase_place": "Bordeaux Wine Shop",
            "rating": 4.5,
            "remind": True,
            "profile_json": {
                "structure": {"acidity": 4, "tannin": 5, "body": 5, "sweetness": 1}
            },
        },
    )
    assert create_res.status_code == 200
    bottle = create_res.json()
    bid = bottle["id"]
    assert bottle["rev"] == 1
    assert bottle["purchase_price"] == 125.0
    assert bottle["rating"] == 4.5
    assert bottle["remind"] is True
    assert bottle["profile_json"]["structure"]["tannin"] == 5

    # Matching If-Match: 1 succeeds and bumps rev -> 2
    ok_patch = client.patch(
        f"/api/v1/cellar/{bid}",
        headers={**hdr, "If-Match": "1"},
        json={"storage_location": "Rack A1", "remind": False},
    )
    assert ok_patch.status_code == 200
    assert ok_patch.json()["rev"] == 2
    assert ok_patch.json()["remind"] is False

    # Stale If-Match: 1 -> 409 conflict with current rev=2
    stale_patch = client.patch(
        f"/api/v1/cellar/{bid}",
        headers={**hdr, "If-Match": "1"},
        json={"storage_location": "Rack Z9"},
    )
    assert stale_patch.status_code == 409
    assert stale_patch.json()["error"]["code"] == "conflict"
    assert stale_patch.json()["error"]["rev"] == 2


def test_f08_golden_dish_to_wine_cases():
    cellar = [
        {
            "id": "btl_steak_red",
            "canonical_producer": "Château Lynch-Bages",
            "canonical_wine_name": "Pauillac",
            "vintage": 2018,
            "wine_type": "red",
            "bottle_count": 2,
            "status": "in_cellar",
            "drink_status": "peak",
            "rating": 4.5,
            "profile_json": {"structure": {"acidity": 4, "tannin": 5, "body": 5, "sweetness": 1}},
        },
        {
            "id": "btl_oyster_white",
            "canonical_producer": "Domaine William Fèvre",
            "canonical_wine_name": "Chablis",
            "vintage": 2023,
            "wine_type": "white",
            "bottle_count": 2,
            "status": "in_cellar",
            "drink_status": "ready",
            "rating": 4.5,
            "profile_json": {"structure": {"acidity": 5, "tannin": 1, "body": 2, "sweetness": 1}},
        },
        {
            "id": "btl_spicy_riesling",
            "canonical_producer": "Dr. Loosen",
            "canonical_wine_name": "Mosel Kabinett",
            "vintage": 2022,
            "wine_type": "white",
            "bottle_count": 1,
            "status": "in_cellar",
            "drink_status": "ready",
            "rating": 4.0,
            "profile_json": {"structure": {"acidity": 5, "tannin": 1, "body": 2, "sweetness": 3}},
        },
    ]

    # Golden case 1: steak -> tannic red wins
    steak = recommend_for_tonight(["red_meat"], cellar)
    assert steak["mode"] == "cellar"
    assert steak["bottles"][0]["bottle_id"] == "btl_steak_red"

    # Golden case 2: oysters -> crisp dry white wins
    oysters = recommend_for_tonight(["shellfish"], cellar)
    assert oysters["bottles"][0]["bottle_id"] == "btl_oyster_white"

    # Golden case 3: spicy -> off-dry Riesling wins
    spicy = recommend_for_tonight(["spicy"], cellar)
    assert spicy["bottles"][0]["bottle_id"] == "btl_spicy_riesling"


def test_f08_tonight_endpoint_free_teaser_and_plus_unlock(make_user_header):
    from app.api.routes import get_db

    db = get_db()
    uid = str(uuid.uuid4())
    hdr = make_user_header(uid)

    # Seed 2 bottles in user's cellar
    for name, wtype in [("Pauillac", "red"), ("Chablis", "white")]:
        client.post(
            "/api/v1/cellar",
            headers=hdr,
            json={"canonical_producer": "Domaine", "canonical_wine_name": name, "wine_type": wtype, "bottle_count": 2},
        )

    # Free user: rank #1 visible, rank #2 locked teaser
    r_free = client.post("/api/v1/tonight", headers=hdr, json={"dish_tags": ["red_meat"], "source": "cellar"})
    assert r_free.status_code == 200
    body_free = r_free.json()
    assert body_free["mode"] == "cellar"
    assert body_free["bottles"][0]["locked"] is False
    assert body_free["bottles"][1]["locked"] is True

    # F09 source="any" returns deterministic wine styles
    r_any = client.post("/api/v1/tonight", headers=hdr, json={"dish_tags": ["shellfish"], "source": "any"})
    assert r_any.status_code == 200
    assert r_any.json()["mode"] == "styles"
    assert len(r_any.json()["styles"]) >= 1

    # Upgrade user to Plus -> all recommendations unlocked
    future = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    db.upsert_entitlement(uid, {"plan": "plus", "status": "active", "expires_at": future, "will_renew": True})
    invalidate_entitlement_cache(uid)

    r_plus = client.post("/api/v1/tonight", headers=hdr, json={"dish_tags": ["red_meat"], "source": "cellar"})
    assert r_plus.status_code == 200
    assert all(not b["locked"] for b in r_plus.json()["bottles"])


def test_f05_photo_upload_url_plan_gating_and_validation(make_user_header):
    from app.api.routes import get_db

    db = get_db()
    uid = str(uuid.uuid4())
    hdr = make_user_header(uid)

    # Free user: thumb allowed
    r_thumb = client.post(
        "/api/v1/photos/upload-url",
        headers=hdr,
        json={"kind": "thumb", "content_type": "image/jpeg", "bytes": 40_000},
    )
    assert r_thumb.status_code == 200
    assert r_thumb.json()["key"].startswith(f"{uid}/thumb/")

    # Free user: full front photo -> 402 feature_locked
    r_front = client.post(
        "/api/v1/photos/upload-url",
        headers=hdr,
        json={"kind": "front", "content_type": "image/jpeg", "bytes": 400_000},
    )
    assert r_front.status_code == 402
    assert r_front.json()["error"]["code"] == "feature_locked"

    # Upgrade to Plus -> full front photo allowed, >3MB rejected with 413, bad MIME -> 415
    future = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    db.upsert_entitlement(uid, {"plan": "plus", "status": "active", "expires_at": future, "will_renew": True})
    invalidate_entitlement_cache(uid)

    r_plus_front = client.post(
        "/api/v1/photos/upload-url",
        headers=hdr,
        json={"kind": "front", "content_type": "image/jpeg", "bytes": 500_000},
    )
    assert r_plus_front.status_code == 200
    assert r_plus_front.json()["key"].startswith(f"{uid}/front/")

    r_big = client.post(
        "/api/v1/photos/upload-url",
        headers=hdr,
        json={"kind": "front", "content_type": "image/jpeg", "bytes": 4 * 1024 * 1024},
    )
    assert r_big.status_code == 413

    r_mime = client.post(
        "/api/v1/photos/upload-url",
        headers=hdr,
        json={"kind": "front", "content_type": "application/pdf", "bytes": 1000},
    )
    assert r_mime.status_code == 415
