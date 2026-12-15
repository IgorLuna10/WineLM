"""Test FastAPI HTTP endpoints."""

import uuid
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
TEST_DEVICE_A = str(uuid.uuid4())
TEST_DEVICE_B = str(uuid.uuid4())


def test_health_and_healthz_endpoints():
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert data["features"]["ratings_enabled"] is False
    assert data["features"]["device_scoping"] is True

    res_z = client.get("/healthz")
    assert res_z.status_code == 200
    assert res_z.json() == {"ok": True}


def test_device_id_validation_required():
    # Requests without Authorization or X-Device-ID fail with 401 auth_required (or 400/422)
    res = client.get("/api/v1/history")
    assert res.status_code in (400, 401, 422)

    # Invalid UUID should fail with 400
    res = client.get("/api/v1/history", headers={"X-Device-ID": "not-a-uuid"})
    assert res.status_code == 400
    assert "Invalid or missing X-Device-ID" in res.json()["detail"]


def test_explain_endpoint_with_image():
    with open("tests/fixtures/sample_bottle.jpg", "rb") as f:
        img_bytes = f.read()

    response = client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": TEST_DEVICE_A},
        files={"file": ("sample_bottle.jpg", img_bytes, "image/jpeg")},
        data={"additional_context": "Front label"}
    )
    assert response.status_code == 200
    body = response.json()
    assert "summary" in body
    assert body["summary"]["tier"] == "identified_wine"
    assert "drinking_guide" in body
    assert "tasting_notes" in body
    assert "food_pairings" in body
    assert "uncertainties" in body
    assert "traceability_log" in body
    assert "capture_advice" in body
    assert "metrics" in body


def test_explain_endpoint_upload_limits():
    # 1. Unsupported media type (e.g. text/plain)
    res_type = client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": TEST_DEVICE_A},
        files={"file": ("notes.txt", b"just text", "text/plain")},
    )
    assert res_type.status_code == 415

    # 2. File exceeding 8MB
    oversized = b"0" * (8 * 1024 * 1024 + 10)
    res_size = client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": TEST_DEVICE_A},
        files={"file": ("huge.jpg", oversized, "image/jpeg")},
    )
    assert res_size.status_code == 413


def test_explain_endpoint_with_multiple_images():
    with open("tests/fixtures/sample_bottle.jpg", "rb") as f:
        img_bytes = f.read()

    # Pass 2 images simultaneously (representing front + back label)
    response = client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": TEST_DEVICE_A},
        files=[
            ("files", ("front.jpg", img_bytes, "image/jpeg")),
            ("files", ("back.jpg", img_bytes, "image/jpeg")),
        ],
        data={"additional_context": "Front and back labels"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["tier"] == "identified_wine"
    assert body["capture_advice"]["needs_second_photo"] is False


def test_device_isolation_for_history_and_cellar():
    # 1. Test history retrieval for Device A (should contain the scans from the above tests)
    history_res = client.get("/api/v1/history", headers={"X-Device-ID": TEST_DEVICE_A})
    assert history_res.status_code == 200
    history_a = history_res.json()
    assert isinstance(history_a, list)
    assert len(history_a) > 0

    # Device B should have an empty history
    history_b_res = client.get("/api/v1/history", headers={"X-Device-ID": TEST_DEVICE_B})
    assert history_b_res.status_code == 200
    history_b = history_b_res.json()
    assert history_b == []

    # 2. Test Cellar Bottle creation on Device A
    new_bottle = {
        "canonical_producer": "Domaine Test",
        "canonical_wine_name": "Mercurey 1er Cru",
        "vintage": 2020,
        "appellation": "Mercurey",
        "wine_type": "red",
        "bottle_count": 3,
        "storage_location": "Rack B, Row 2",
        "user_notes": "Gift from cellar visit",
        "drink_window": "2024-2030"
    }
    create_res = client.post(
        "/api/v1/cellar",
        headers={"X-Device-ID": TEST_DEVICE_A},
        json=new_bottle,
    )
    assert create_res.status_code == 200
    created = create_res.json()
    assert created["id"].startswith("btl_")
    bottle_id = created["id"]

    # 3. Test Cellar retrieval: Device A sees it, Device B does not
    cellar_a = client.get("/api/v1/cellar", headers={"X-Device-ID": TEST_DEVICE_A}).json()
    assert any(b["id"] == bottle_id for b in cellar_a)

    cellar_b = client.get("/api/v1/cellar", headers={"X-Device-ID": TEST_DEVICE_B}).json()
    assert not any(b["id"] == bottle_id for b in cellar_b)

    # 4. Device B cannot delete Device A's bottle
    del_unauth = client.delete(f"/api/v1/cellar/{bottle_id}", headers={"X-Device-ID": TEST_DEVICE_B})
    assert del_unauth.status_code == 404

    # 5. Device A can delete its own bottle
    del_res = client.delete(f"/api/v1/cellar/{bottle_id}", headers={"X-Device-ID": TEST_DEVICE_A})
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "deleted"


def test_canonical_wine_search_endpoints():
    search_res = client.get("/api/v1/wines/search?q=Mercurey")
    assert search_res.status_code == 200
    candidates = search_res.json()
    assert isinstance(candidates, list)


def test_website_pages_and_static_assets():
    res_root = client.get("/")
    assert res_root.status_code == 200
    assert "WineLM" in res_root.text

    res_privacy = client.get("/privacy")
    assert res_privacy.status_code == 200
    assert "Privacy Policy" in res_privacy.text
    assert "support@winelm.app" in res_privacy.text

    res_support = client.get("/support")
    assert res_support.status_code == 200
    assert "Support" in res_support.text
    assert "support@winelm.app" in res_support.text

    res_css = client.get("/assets/style.css")
    assert res_css.status_code == 200
    assert "--wine:" in res_css.text


def test_magic_bytes_validation_rejects_fake_images():
    fake_img = b"This is just a plain text file pretending to be JPEG."
    res = client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": TEST_DEVICE_A},
        files={"file": ("fake.jpg", fake_img, "image/jpeg")},
    )
    assert res.status_code == 415
    assert "not a supported image" in res.json()["detail"]


def test_content_length_middleware_rejection():
    # Middleware rejects when Content-Length exceeds MAX_TOTAL_UPLOAD_BYTES + 512KB (16.5 MB)
    res = client.post(
        "/api/v1/explain",
        headers={
            "X-Device-ID": TEST_DEVICE_A,
            "Content-Length": str(17 * 1024 * 1024),
        },
    )
    assert res.status_code == 413
    assert res.json()["detail"] == "Image too large."


def test_delete_my_data_compliance():
    dev_x = str(uuid.uuid4())
    dev_y = str(uuid.uuid4())

    # Add cellar bottles for both devices
    b_data = {
        "canonical_producer": "Domaine Compliance",
        "canonical_wine_name": "Test Wine",
        "vintage": 2021,
        "appellation": "Test AOC",
        "wine_type": "red",
        "bottle_count": 1,
    }
    client.post("/api/v1/cellar", headers={"X-Device-ID": dev_x}, json=b_data)
    client.post("/api/v1/cellar", headers={"X-Device-ID": dev_y}, json=b_data)

    assert len(client.get("/api/v1/cellar", headers={"X-Device-ID": dev_x}).json()) == 1
    assert len(client.get("/api/v1/cellar", headers={"X-Device-ID": dev_y}).json()) == 1

    # Device X requests data deletion
    del_res = client.delete("/api/v1/me", headers={"X-Device-ID": dev_x})
    assert del_res.status_code == 204

    # Device X has no cellar items or history left
    assert len(client.get("/api/v1/cellar", headers={"X-Device-ID": dev_x}).json()) == 0
    assert len(client.get("/api/v1/history", headers={"X-Device-ID": dev_x}).json()) == 0

    # Device Y data is untouched
    assert len(client.get("/api/v1/cellar", headers={"X-Device-ID": dev_y}).json()) == 1


def test_daily_scan_spend_limit():
    from app.api.routes import get_db
    db = get_db()
    day = f"test-{uuid.uuid4()}"

    # Reserve up to limit 3
    assert db.reserve_daily_scan(limit=3, day_str=day) is True
    assert db.reserve_daily_scan(limit=3, day_str=day) is True
    assert db.reserve_daily_scan(limit=3, day_str=day) is True
    # 4th reservation must fail
    assert db.reserve_daily_scan(limit=3, day_str=day) is False


def test_gemini_failure_maps_to_502(monkeypatch):
    from app.api.routes import get_pipeline
    pipeline = get_pipeline()

    async def mock_process_images(*args, **kwargs):
        raise RuntimeError("Internal gemini upstream crash with sensitive info")

    monkeypatch.setattr(pipeline, "process_images", mock_process_images)

    with open("tests/fixtures/sample_bottle.jpg", "rb") as f:
        img_bytes = f.read()

    res = client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": TEST_DEVICE_A},
        files={"file": ("bottle.jpg", img_bytes, "image/jpeg")},
    )
    assert res.status_code == 502
    assert "Label reading is temporarily unavailable" in res.json()["detail"]
    assert "sensitive" not in res.text


def test_web_pages_and_samples():
    res = client.get("/samples")
    assert res.status_code == 200
    assert "Test Label Samples for App Review" in res.text
    assert "chateau_lynch_bages_2018.jpg" in res.text

    res_img = client.get("/assets/samples/chateau_lynch_bages_2018.jpg")
    assert res_img.status_code == 200
    assert res_img.headers["content-type"].startswith("image/")


def test_require_live_vlm_raises_without_key():
    import subprocess
    import sys
    code = "import os; os.environ['REQUIRE_LIVE_VLM'] = '1'; os.environ.pop('GEMINI_API_KEY', None); import app.main"
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert proc.returncode != 0
    assert "REQUIRE_LIVE_VLM=1 but GEMINI_API_KEY is not set" in proc.stderr


def test_security_headers_present():
    res = client.get("/healthz")
    assert res.status_code == 200
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert res.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "camera=(self)" in res.headers["permissions-policy"]
    assert "max-age=31536000" in res.headers["strict-transport-security"]
    assert "default-src 'self'" in res.headers["content-security-policy"]
    assert "frame-ancestors 'none'" in res.headers["content-security-policy"]


def test_p0_01_shared_limiter_and_xff_spoof_protection():
    from types import SimpleNamespace
    from app.api.routes import limiter as routes_limiter
    from app.core.rate_limit import client_ip, limiter as core_limiter

    # Single shared limiter instance across app.main and app.api.routes
    assert app.state.limiter is core_limiter
    assert routes_limiter is core_limiter

    # Direct non-proxy peer ignores spoofed X-Forwarded-For
    direct_req = SimpleNamespace(
        client=SimpleNamespace(host="testclient"),
        headers={"x-forwarded-for": "1.2.3.4"},
    )
    assert client_ip(direct_req) == "testclient"

    # Private proxy peer picks rightmost public IP, ignoring spoofed leftmost hop
    proxy_req = SimpleNamespace(
        client=SimpleNamespace(host="10.204.1.12"),
        headers={"x-forwarded-for": "1.2.3.4, 88.99.10.20"},
    )
    assert client_ip(proxy_req) == "88.99.10.20"

    # Varying XFF headers across 12 requests still triggers 429 on 10/min endpoint
    core_limiter._storage.reset()
    dev = str(uuid.uuid4())
    statuses = []
    for i in range(12):
        r = client.delete(
            "/api/v1/me",
            headers={
                "X-Device-ID": dev,
                "X-Forwarded-For": f"203.0.113.{i + 1}",
            },
        )
        statuses.append(r.status_code)
    core_limiter._storage.reset()
    assert 429 in statuses, f"Expected 429 with spoofed XFF headers, got {statuses}"


def test_p0_02_upload_file_count_and_cumulative_cap(monkeypatch):
    from app.api import routes as api_routes

    with open("tests/fixtures/sample_bottle.jpg", "rb") as f:
        img_bytes = f.read()

    # 4 files exceeds MAX_UPLOAD_FILES (3) -> 400
    res_four = client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": TEST_DEVICE_A},
        files=[("files", (f"img{i}.jpg", img_bytes, "image/jpeg")) for i in range(4)],
    )
    assert res_four.status_code == 400
    assert "at most 3 photos" in res_four.json()["detail"]

    # Cumulative byte cap across multiple valid images -> 413
    monkeypatch.setattr(api_routes, "MAX_TOTAL_UPLOAD_BYTES", len(img_bytes) * 2 - 10)
    res_cum = client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": TEST_DEVICE_A},
        files=[
            ("files", ("front.jpg", img_bytes, "image/jpeg")),
            ("files", ("back.jpg", img_bytes, "image/jpeg")),
        ],
    )
    assert res_cum.status_code == 413


def test_p0_03_context_cellar_and_decompression_bomb_caps(monkeypatch):
    import struct
    import zlib
    from app.api import routes as api_routes
    from app.pipeline.extraction import _sanitize_uncertainties

    with open("tests/fixtures/sample_bottle.jpg", "rb") as f:
        img_bytes = f.read()

    # additional_context > 200 chars -> 400
    res_ctx = client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": TEST_DEVICE_A},
        files={"file": ("bottle.jpg", img_bytes, "image/jpeg")},
        data={"additional_context": "A" * 201},
    )
    assert res_ctx.status_code == 400
    assert "200 characters" in res_ctx.json()["detail"]

    # Oversized cellar string / bottle_count -> 422
    res_long = client.post(
        "/api/v1/cellar",
        headers={"X-Device-ID": TEST_DEVICE_A},
        json={
            "canonical_producer": "P" * 205,
            "canonical_wine_name": "Valid Wine",
            "bottle_count": 1,
        },
    )
    assert res_long.status_code == 422

    res_qty = client.post(
        "/api/v1/cellar",
        headers={"X-Device-ID": TEST_DEVICE_A},
        json={
            "canonical_producer": "Valid Producer",
            "canonical_wine_name": "Valid Wine",
            "bottle_count": 1000,
        },
    )
    assert res_qty.status_code == 422

    # Per-device cellar bottle cap -> 403
    cap_dev = str(uuid.uuid4())
    monkeypatch.setattr(api_routes, "MAX_CELLAR_BOTTLES_PER_DEVICE", 2)
    payload = {"canonical_producer": "Estate", "canonical_wine_name": "Cuvee", "bottle_count": 1}
    assert client.post("/api/v1/cellar", headers={"X-Device-ID": cap_dev}, json=payload).status_code == 200
    assert client.post("/api/v1/cellar", headers={"X-Device-ID": cap_dev}, json=payload).status_code == 200
    res_cap = client.post("/api/v1/cellar", headers={"X-Device-ID": cap_dev}, json=payload)
    assert res_cap.status_code == 403
    client.delete("/api/v1/me", headers={"X-Device-ID": cap_dev})

    # Minimal valid PNG header claiming 10000x10000 (100 MP > 25 MP cap) -> 413
    ihdr_data = struct.pack(">IIBBBBB", 10000, 10000, 8, 2, 0, 0, 0)
    ihdr_crc = struct.pack(">I", zlib.crc32(b"IHDR" + ihdr_data) & 0xFFFFFFFF)
    iend_crc = struct.pack(">I", zlib.crc32(b"IEND") & 0xFFFFFFFF)
    bomb_png = (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", len(ihdr_data)) + b"IHDR" + ihdr_data + ihdr_crc
        + struct.pack(">I", 0) + b"IEND" + iend_crc
    )
    res_bomb = client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": TEST_DEVICE_A},
        files={"file": ("bomb.png", bomb_png, "image/png")},
    )
    assert res_bomb.status_code == 413

    # URL sanitization in uncertainties
    cleaned = _sanitize_uncertainties(["Check https://evil.example/phish for info"])
    assert cleaned == ["Check for info"]


def test_p0_09_strict_cors_blocks_rogue_subdomains():
    rogue = client.options(
        "/healthz",
        headers={
            "Origin": "https://winelm-evil.onrender.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in rogue.headers

    allowed = client.options(
        "/healthz",
        headers={
            "Origin": "capacitor://localhost",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.headers.get("access-control-allow-origin") == "capacitor://localhost"


def test_cellar_2_0_patch_consume_stats_and_journal():
    dev = str(uuid.uuid4())
    # 1. Add bottle with structured drink window & tags
    create = client.post(
        "/api/v1/cellar",
        headers={"X-Device-ID": dev},
        json={
            "canonical_producer": "San Ghjuvà",
            "canonical_wine_name": "Armunia",
            "vintage": 2025,
            "appellation": "Île de Beauté",
            "wine_type": "white",
            "bottle_count": 2,
            "drink_window": "2025–2028",
            "drink_from_year": 2025,
            "drink_to_year": 2028,
            "peak_year": 2026,
            "tags": ["corsica", "seafood"],
        },
    )
    assert create.status_code == 200
    bottle = create.json()
    bid = bottle["id"]
    assert bottle["tags"] == ["corsica", "seafood"]
    assert bottle["drink_status"] in ("peak", "ready")

    # 2. PATCH quantity, location, notes
    patched = client.patch(
        f"/api/v1/cellar/{bid}",
        headers={"X-Device-ID": dev},
        json={"bottle_count": 3, "storage_location": "Fridge Shelf 1", "user_notes": "Chill to 9C"},
    )
    assert patched.status_code == 200
    assert patched.json()["bottle_count"] == 3
    assert patched.json()["storage_location"] == "Fridge Shelf 1"

    # 3. Stats reflect 3 bottles
    stats = client.get("/api/v1/cellar/stats", headers={"X-Device-ID": dev})
    assert stats.status_code == 200
    assert stats.json()["total_bottles"] == 3
    assert stats.json()["by_type"]["white"] == 3

    # 4. Consume 1 bottle with private tasting note -> qty 2 + journal entry created
    consumed = client.post(
        f"/api/v1/cellar/{bid}/consume",
        headers={"X-Device-ID": dev},
        json={"quantity": 1, "occasion": "Oysters dinner", "rating_private": 5, "note": "Crisp saline finish"},
    )
    assert consumed.status_code == 200
    assert consumed.json()["bottle"]["bottle_count"] == 2
    assert consumed.json()["bottle"]["status"] == "in_cellar"
    assert consumed.json()["journal_entry"] is not None
    assert consumed.json()["journal_entry"]["rating_private"] == 5

    # 5. Journal lists the entry & DELETE /api/v1/me wipes both cellar & journal
    journal = client.get("/api/v1/journal", headers={"X-Device-ID": dev}).json()
    assert len(journal) == 1
    assert client.delete("/api/v1/me", headers={"X-Device-ID": dev}).status_code == 204
    assert client.get("/api/v1/cellar", headers={"X-Device-ID": dev}).json() == []
    assert client.get("/api/v1/journal", headers={"X-Device-ID": dev}).json() == []




