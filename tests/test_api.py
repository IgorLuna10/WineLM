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
    # Requests without X-Device-ID should fail with 422 or 400
    res = client.get("/api/v1/history")
    assert res.status_code in (400, 422)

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
    # Middleware rejects when Content-Length exceeds MAX_UPLOAD_BYTES + 512KB
    res = client.post(
        "/api/v1/explain",
        headers={
            "X-Device-ID": TEST_DEVICE_A,
            "Content-Length": str(9 * 1024 * 1024),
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


