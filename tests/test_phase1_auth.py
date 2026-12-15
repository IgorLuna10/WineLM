"""Phase 1 Account & Security Tests (§3.9):
- ES256 JWKS verification (valid, expired, tampered, wrong aud/iss, alg=none rejected)
- Apple refresh token Fernet encryption at rest
- Two-user IDOR isolation across every route (even on a shared X-Device-ID)
- Guest -> Account atomic claim, idempotency, and 409 device_already_claimed
- GET /me, PATCH /me, GET /me/export (GDPR), DELETE /me/account (+ Apple revoke & Supabase delete)
"""

from __future__ import annotations

import time
import uuid
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from app.auth.apple import decrypt_refresh_token, encrypt_refresh_token
from app.auth.jwt import TokenVerificationError, verify_supabase_jwt
from app.main import app

client = TestClient(app)

ISSUER = "https://project.supabase.co/auth/v1"


@pytest.fixture(scope="module")
def es256_keys():
    priv_a = ec.generate_private_key(ec.SECP256R1())
    pub_a = priv_a.public_key()
    priv_other = ec.generate_private_key(ec.SECP256R1())
    return priv_a, pub_a, priv_other


def _make_jwt(private_key, sub: str, *, email: str | None = None, aud: str = "authenticated", iss: str = ISSUER, exp_offset: int = 300):
    now = int(time.time())
    payload = {
        "sub": sub,
        "aud": aud,
        "iss": iss,
        "iat": now,
        "exp": now + exp_offset,
        "role": "service_role",  # Must be ignored by verifier
    }
    if email:
        payload["email"] = email
    return jwt.encode(payload, private_key, algorithm="ES256", headers={"kid": "test-kid"})


def test_jwt_verification_strict_checks(es256_keys):
    priv, pub, priv_other = es256_keys
    user_id = str(uuid.uuid4())

    class FakeJWKSClient:
        def get_signing_key_from_jwt(self, _token: str):
            return SimpleNamespace(key=pub)

    jwks = FakeJWKSClient()

    # 1. Valid ES256 token passes
    good = _make_jwt(priv, user_id, email="Alice@Example.com")
    claims = verify_supabase_jwt(good, jwks_client=jwks, expected_issuer=ISSUER)
    assert claims.user_id == user_id
    assert claims.email == "alice@example.com"

    # 2. Expired token (past 30s leeway) fails
    expired = _make_jwt(priv, user_id, exp_offset=-120)
    with pytest.raises(TokenVerificationError):
        verify_supabase_jwt(expired, jwks_client=jwks, expected_issuer=ISSUER)

    # 3. Wrong signature fails
    tampered = _make_jwt(priv_other, user_id)
    with pytest.raises(TokenVerificationError):
        verify_supabase_jwt(tampered, jwks_client=jwks, expected_issuer=ISSUER)

    # 4. Wrong audience fails
    wrong_aud = _make_jwt(priv, user_id, aud="wrong-aud")
    with pytest.raises(TokenVerificationError):
        verify_supabase_jwt(wrong_aud, jwks_client=jwks, expected_issuer=ISSUER)

    # 5. Wrong issuer fails
    wrong_iss = _make_jwt(priv, user_id, iss="https://evil.example/auth/v1")
    with pytest.raises(TokenVerificationError):
        verify_supabase_jwt(wrong_iss, jwks_client=jwks, expected_issuer=ISSUER)

    # 6. alg: none token rejected
    unsigned = jwt.encode({"sub": user_id, "aud": "authenticated", "exp": int(time.time()) + 300}, key=None, algorithm="none")
    with pytest.raises(TokenVerificationError):
        verify_supabase_jwt(unsigned, jwks_client=jwks, expected_issuer=ISSUER)

    # 7. HS256 rejected when JWKS client is active (no algorithm confusion)
    hs_token = jwt.encode(
        {"sub": user_id, "aud": "authenticated", "iss": ISSUER, "exp": int(time.time()) + 300},
        "secret",
        algorithm="HS256",
    )
    with pytest.raises(TokenVerificationError):
        verify_supabase_jwt(hs_token, jwks_client=jwks, expected_issuer=ISSUER)


def test_apple_refresh_token_fernet_roundtrip():
    key = "test-passphrase-for-apple-refresh-encryption"
    token = "r.apple.refresh.token.12345"
    enc = encrypt_refresh_token(token, enc_key=key)
    assert enc != token
    assert decrypt_refresh_token(enc, enc_key=key) == token
    assert decrypt_refresh_token(enc, enc_key="wrong-key") is None


@pytest.fixture
def patched_hs256_auth(monkeypatch):
    """Configures deterministic HS256 auth in test env so HTTP routes verify real signed JWTs."""
    secret = "test-winelm-phase1-jwt-secret-32-bytes-minimum"
    monkeypatch.delenv("SUPABASE_JWKS_URL", raising=False)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.setenv("SUPABASE_JWT_SECRET", secret)
    monkeypatch.setenv("SUPABASE_JWT_ISSUER", ISSUER)

    def make_bearer(user_id: str, email: str = "user@example.com") -> str:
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
        return f"Bearer {tok}"

    return make_bearer


def test_me_guest_and_user_profile_patch(patched_hs256_auth):
    guest_dev = str(uuid.uuid4())
    res_guest = client.get("/api/v1/me", headers={"X-Device-ID": guest_dev})
    assert res_guest.status_code == 200
    assert res_guest.json()["plan"] == "guest"
    assert res_guest.json()["user"] is None

    # Guest cannot PATCH /me -> 401 auth_required
    res_guest_patch = client.patch(
        "/api/v1/me",
        headers={"X-Device-ID": guest_dev},
        json={"display_name": "Guest"},
    )
    assert res_guest_patch.status_code == 401
    assert res_guest_patch.json()["error"]["code"] == "auth_required"

    # Invalid bearer token -> 401 invalid_token
    res_bad = client.get("/api/v1/me", headers={"Authorization": "Bearer not.a.jwt"})
    assert res_bad.status_code == 401
    assert res_bad.json()["error"]["code"] == "invalid_token"

    # Authenticated user -> profile lazy-created & masked email
    user_id = str(uuid.uuid4())
    auth_header = patched_hs256_auth(user_id, email="igor@winelm.app")
    res_user = client.get("/api/v1/me", headers={"Authorization": auth_header})
    assert res_user.status_code == 200
    body = res_user.json()
    assert body["plan"] == "free"
    assert body["user"]["id"] == user_id
    assert body["user"]["email_masked"] == "i***@winelm.app"

    # PATCH /me updates display_name, locale, units
    res_patch = client.patch(
        "/api/v1/me",
        headers={"Authorization": auth_header},
        json={"display_name": "Igor", "locale": "fr", "units": "imperial"},
    )
    assert res_patch.status_code == 200
    assert res_patch.json()["display_name"] == "Igor"
    assert res_patch.json()["locale"] == "fr"
    assert res_patch.json()["units"] == "imperial"


def test_two_user_idor_isolation_on_every_route(patched_hs256_auth):
    shared_device = str(uuid.uuid4())
    user_a = str(uuid.uuid4())
    user_b = str(uuid.uuid4())
    hdr_a = {"Authorization": patched_hs256_auth(user_a, "a@example.com"), "X-Device-ID": shared_device}
    hdr_b = {"Authorization": patched_hs256_auth(user_b, "b@example.com"), "X-Device-ID": shared_device}

    # User A scans a bottle
    with open("tests/fixtures/sample_bottle.jpg", "rb") as f:
        img_bytes = f.read()
    scan_res = client.post(
        "/api/v1/explain",
        headers=hdr_a,
        files={"file": ("bottle.jpg", img_bytes, "image/jpeg")},
    )
    assert scan_res.status_code == 200

    hist_a = client.get("/api/v1/history", headers=hdr_a).json()
    assert len(hist_a) == 1
    scan_id_a = hist_a[0]["id"]

    # User B on the SAME device sees 0 scans and gets 404 on User A's scan_id
    assert client.get("/api/v1/history", headers=hdr_b).json() == []
    assert client.get(f"/api/v1/history/{scan_id_a}", headers=hdr_b).status_code == 404

    # User A creates a cellar bottle and consumes 1 with a journal note
    bottle_a = client.post(
        "/api/v1/cellar",
        headers=hdr_a,
        json={"canonical_producer": "Domaine A", "canonical_wine_name": "Cuvée Privée", "bottle_count": 2},
    ).json()
    bid = bottle_a["id"]
    consumed = client.post(
        f"/api/v1/cellar/{bid}/consume",
        headers=hdr_a,
        json={"quantity": 1, "occasion": "Private dinner", "note": "Great", "rating_private": 5},
    ).json()
    jid = consumed["journal_entry"]["id"]

    # User B cannot read, patch, consume, or delete User A's bottle or journal even with same device
    assert client.get("/api/v1/cellar", headers=hdr_b).json() == []
    assert client.get("/api/v1/cellar/stats", headers=hdr_b).json()["total_bottles"] == 0
    assert client.patch(f"/api/v1/cellar/{bid}", headers=hdr_b, json={"bottle_count": 99}).status_code == 404
    assert client.post(f"/api/v1/cellar/{bid}/consume", headers=hdr_b, json={"quantity": 1}).status_code == 404
    assert client.delete(f"/api/v1/cellar/{bid}", headers=hdr_b).status_code == 404
    assert client.get("/api/v1/journal", headers=hdr_b).json() == []
    assert client.delete(f"/api/v1/journal/{jid}", headers=hdr_b).status_code == 404


def test_guest_claim_idempotency_conflict_export_and_account_deletion(patched_hs256_auth, monkeypatch):
    guest_dev = str(uuid.uuid4())
    user_1 = str(uuid.uuid4())
    user_2 = str(uuid.uuid4())
    hdr_1 = {"Authorization": patched_hs256_auth(user_1, "owner@example.com"), "X-Device-ID": guest_dev}
    hdr_2 = {"Authorization": patched_hs256_auth(user_2, "other@example.com"), "X-Device-ID": guest_dev}

    # 1. Guest records a scan and cellar bottle before signing in
    with open("tests/fixtures/sample_bottle.jpg", "rb") as f:
        img_bytes = f.read()
    assert client.post(
        "/api/v1/explain",
        headers={"X-Device-ID": guest_dev},
        files={"file": ("bottle.jpg", img_bytes, "image/jpeg")},
    ).status_code == 200
    assert client.post(
        "/api/v1/cellar",
        headers={"X-Device-ID": guest_dev},
        json={"canonical_producer": "Guest Estate", "canonical_wine_name": "Guest Reserve", "bottle_count": 1},
    ).status_code == 200

    # 2. User 1 claims the guest device -> rows move atomically
    claim_1 = client.post("/api/v1/auth/claim", headers=hdr_1)
    assert claim_1.status_code == 200
    c1 = claim_1.json()
    assert c1["moved_scans"] == 1
    assert c1["moved_cellar"] == 1
    assert c1["already_claimed"] is False

    # 3. Repeat claim by User 1 is idempotent
    claim_repeat = client.post("/api/v1/auth/claim", headers=hdr_1)
    assert claim_repeat.status_code == 200
    assert claim_repeat.json()["moved_scans"] == 0
    assert claim_repeat.json()["already_claimed"] is True

    # 4. Different User 2 attempting to claim same device -> 409 device_already_claimed
    claim_conflict = client.post("/api/v1/auth/claim", headers=hdr_2)
    assert claim_conflict.status_code == 409
    assert claim_conflict.json()["error"]["code"] == "device_already_claimed"

    # 5. User 1 exports all data via GDPR /me/export
    export_res = client.get("/api/v1/me/export", headers=hdr_1)
    assert export_res.status_code == 200
    exp = export_res.json()
    assert exp["profile"]["id"] == user_1
    assert "apple_refresh_token_enc" not in exp["profile"]
    assert len(exp["scan_history"]) == 1
    assert len(exp["cellar_bottles"]) == 1

    # 6. Account deletion revokes Apple token (if linked), calls Supabase Admin delete, and leaves zero rows
    from app.api.routes import get_db
    import app.auth.routes as auth_routes

    db = get_db()
    monkeypatch.setenv("APPLE_REFRESH_TOKEN_ENC_KEY", "unit-test-enc-key")
    db.set_apple_refresh_token(user_1, encrypt_refresh_token("apple.refresh.xyz", enc_key="unit-test-enc-key"))

    revoked_calls = []
    deleted_auth_users = []

    async def fake_revoke(enc_tok):
        revoked_calls.append(enc_tok)
        return True

    async def fake_supabase_delete(uid):
        deleted_auth_users.append(uid)
        return True

    monkeypatch.setattr(auth_routes, "revoke_apple_refresh_token", fake_revoke)
    monkeypatch.setattr(auth_routes, "delete_supabase_auth_user", fake_supabase_delete)

    del_res = client.delete("/api/v1/me/account", headers=hdr_1)
    assert del_res.status_code == 204
    assert len(revoked_calls) == 1
    assert deleted_auth_users == [user_1]

    # Zero data remains for User 1
    assert db.get_profile(user_1) is None
    assert db.get_scan_history(user_id=user_1) == []
    assert db.get_cellar_bottles(user_id=user_1) == []
    assert db.get_journal_entries(user_id=user_1) == []
