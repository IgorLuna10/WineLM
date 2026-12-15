"""Phase 5 Launch, Observability, Legal Pages & Privacy Manifest tests."""

from __future__ import annotations

import json
import logging
import plistlib
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.logging import JsonLogFormatter, hash_principal, make_request_id
from app.main import app


client = TestClient(app)
REPO_ROOT = Path(__file__).resolve().parents[1]


def test_legal_and_marketing_pages_served_with_security_headers():
    for path, expected_snippet in [
        ("/", "WineLM Plus"),
        ("/privacy", "Google's Gemini API"),
        ("/terms", "fair-use soft cap of 300"),
        ("/support", "Restore purchases"),
    ]:
        res = client.get(path)
        assert res.status_code == 200, f"{path} failed with {res.status_code}"
        assert expected_snippet in res.text
        assert "Enjoy responsibly." in res.text
        assert res.headers.get("x-request-id")
        assert res.headers.get("strict-transport-security")
        assert res.headers.get("content-security-policy")
        assert res.headers.get("x-frame-options") == "DENY"


def test_request_id_propagation_and_sanitization():
    res = client.get("/healthz", headers={"X-Request-ID": "req_abc-123"})
    assert res.status_code == 200
    assert res.json() == {"ok": True}
    assert res.headers.get("x-request-id") == "req_abc-123"

    # Unsafe characters stripped cleanly
    assert make_request_id("  bad!@#id_42  ") == "badid_42"
    assert len(make_request_id(None)) == 16


def test_json_log_formatter_and_principal_hashing():
    hashed = hash_principal("device-secret-uuid")
    assert hashed is not None and len(hashed) == 12
    assert "device-secret-uuid" not in hashed
    assert hash_principal(None) is None

    formatter = JsonLogFormatter()
    rec = logging.LogRecord(
        name="winelm",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="http_request",
        args=(),
        exc_info=None,
    )
    rec.structured = {"request_id": "abc", "status": 200}
    parsed = json.loads(formatter.format(rec))
    assert parsed["msg"] == "http_request"
    assert parsed["request_id"] == "abc"
    assert parsed["status"] == 200


def test_ios_privacy_manifest_valid_and_no_tracking():
    manifest_path = REPO_ROOT / "mobile" / "ios" / "App" / "App" / "PrivacyInfo.xcprivacy"
    assert manifest_path.exists()
    with manifest_path.open("rb") as f:
        plist = plistlib.load(f)

    assert plist["NSPrivacyTracking"] is False
    assert plist["NSPrivacyTrackingDomains"] == []

    data_types = {entry["NSPrivacyCollectedDataType"] for entry in plist["NSPrivacyCollectedDataTypes"]}
    assert {
        "NSPrivacyCollectedDataTypePhotosorVideos",
        "NSPrivacyCollectedDataTypeDeviceID",
        "NSPrivacyCollectedDataTypeEmailAddress",
        "NSPrivacyCollectedDataTypePurchaseHistory",
        "NSPrivacyCollectedDataTypeProductInteraction",
    }.issubset(data_types)

    api_types = {entry["NSPrivacyAccessedAPIType"] for entry in plist["NSPrivacyAccessedAPITypes"]}
    assert "NSPrivacyAccessedAPICategoryUserDefaults" in api_types
