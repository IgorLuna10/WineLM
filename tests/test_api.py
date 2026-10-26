"""Test FastAPI HTTP endpoints."""

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_endpoint():
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert data["features"]["ratings_enabled"] is False
    assert data["features"]["social_features"] is False


def test_explain_endpoint_with_image():
    with open("tests/fixtures/sample_bottle.jpg", "rb") as f:
        img_bytes = f.read()

    response = client.post(
        "/api/v1/explain",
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


def test_explain_endpoint_with_multiple_images():
    with open("tests/fixtures/sample_bottle.jpg", "rb") as f:
        img_bytes = f.read()

    # Pass 2 images simultaneously (representing front + back label)
    response = client.post(
        "/api/v1/explain",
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


def test_history_and_cellar_endpoints():
    # 1. Test history retrieval (should contain the scans from the above tests)
    history_res = client.get("/api/v1/history")
    assert history_res.status_code == 200
    history = history_res.json()
    assert isinstance(history, list)
    assert len(history) > 0
    assert "headline" in history[0]

    # 2. Test Cellar Bottle creation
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
    create_res = client.post("/api/v1/cellar", json=new_bottle)
    assert create_res.status_code == 200
    created = create_res.json()
    assert created["id"].startswith("btl_")
    bottle_id = created["id"]

    # 3. Test Cellar retrieval
    cellar_res = client.get("/api/v1/cellar")
    assert cellar_res.status_code == 200
    cellar = cellar_res.json()
    assert any(b["id"] == bottle_id for b in cellar)

    # 4. Test Wine search
    search_res = client.get("/api/v1/wines/search?q=Mercurey")
    assert search_res.status_code == 200
    candidates = search_res.json()
    assert isinstance(candidates, list)

    # 5. Test Cellar Deletion
    del_res = client.delete(f"/api/v1/cellar/{bottle_id}")
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "deleted"

