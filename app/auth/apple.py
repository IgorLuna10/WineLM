"""Sign in with Apple token encryption, code exchange, and account-deletion revocation (§3.7 & §11.2).

Apple App Review Guideline 5.1.1(v) requires revoking Sign in with Apple refresh tokens
when a user deletes their account.
"""

from __future__ import annotations

import base64
import hashlib
import logging
import os
import time
from typing import Optional

import httpx
import jwt
from cryptography.fernet import Fernet, InvalidToken

logger = logging.getLogger(__name__)

APPLE_TOKEN_URL = "https://appleid.apple.com/auth/token"
APPLE_REVOKE_URL = "https://appleid.apple.com/auth/revoke"


def _get_fernet(enc_key: Optional[str] = None) -> Optional[Fernet]:
    raw = (enc_key if enc_key is not None else os.getenv("APPLE_REFRESH_TOKEN_ENC_KEY") or "").strip()
    if not raw:
        return None
    try:
        return Fernet(raw.encode("utf-8"))
    except Exception:
        # Derive a deterministic 32-byte urlsafe key if a passphrase was supplied
        digest = hashlib.sha256(raw.encode("utf-8")).digest()
        return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_refresh_token(plaintext: str, enc_key: Optional[str] = None) -> str:
    """Encrypts an Apple refresh token at rest using Fernet (AES-128-CBC + HMAC-SHA256)."""
    fernet = _get_fernet(enc_key)
    if fernet is None:
        raise RuntimeError("APPLE_REFRESH_TOKEN_ENC_KEY is not configured.")
    return fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_refresh_token(ciphertext: str, enc_key: Optional[str] = None) -> Optional[str]:
    """Decrypts a stored Apple refresh token; returns None if key missing or tampered."""
    fernet = _get_fernet(enc_key)
    if fernet is None or not ciphertext:
        return None
    try:
        return fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        logger.warning("Failed to decrypt stored Apple refresh token (key mismatch or corrupted).")
        return None


def build_apple_client_secret(
    *,
    team_id: Optional[str] = None,
    key_id: Optional[str] = None,
    private_key_pem: Optional[str] = None,
    bundle_id: Optional[str] = None,
    ttl_seconds: int = 300,
) -> Optional[str]:
    """Builds a short-lived ES256 client_secret JWT for Apple's /auth/token & /auth/revoke APIs."""
    t_id = (team_id or os.getenv("APPLE_TEAM_ID") or "").strip()
    k_id = (key_id or os.getenv("APPLE_KEY_ID") or "").strip()
    b_id = (bundle_id or os.getenv("APPLE_BUNDLE_ID") or "com.igorluna.winelm").strip()
    raw_key = (private_key_pem or os.getenv("APPLE_PRIVATE_KEY") or "").strip()

    if not (t_id and k_id and raw_key):
        return None

    # Allow private key either as raw PEM (with literal \n) or path to Render secret file
    if os.path.isfile(raw_key):
        with open(raw_key, "r", encoding="utf-8") as f:
            pem = f.read()
    else:
        pem = raw_key.replace("\\n", "\n")

    now = int(time.time())
    payload = {
        "iss": t_id,
        "iat": now,
        "exp": now + ttl_seconds,
        "aud": "https://appleid.apple.com",
        "sub": b_id,
    }
    return jwt.encode(payload, pem, algorithm="ES256", headers={"kid": k_id})


async def exchange_apple_auth_code(authorization_code: str) -> Optional[str]:
    """Exchanges an iOS Sign in with Apple authorization_code for a refresh_token."""
    client_secret = build_apple_client_secret()
    if not client_secret:
        logger.info("Apple server credentials not configured; skipping authorization_code exchange.")
        return None

    bundle_id = (os.getenv("APPLE_BUNDLE_ID") or "com.igorluna.winelm").strip()
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            APPLE_TOKEN_URL,
            data={
                "client_id": bundle_id,
                "client_secret": client_secret,
                "code": authorization_code,
                "grant_type": "authorization_code",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
    if resp.status_code != 200:
        logger.warning("Apple token exchange failed with HTTP %d", resp.status_code)
        return None
    data = resp.json()
    return data.get("refresh_token")


async def revoke_apple_refresh_token(encrypted_token: Optional[str]) -> bool:
    """Revokes a user's Sign in with Apple refresh token during account deletion."""
    if not encrypted_token:
        return False
    refresh_token = decrypt_refresh_token(encrypted_token)
    if not refresh_token:
        return False
    client_secret = build_apple_client_secret()
    if not client_secret:
        logger.warning("Cannot revoke Apple token: Apple server credentials not configured.")
        return False

    bundle_id = (os.getenv("APPLE_BUNDLE_ID") or "com.igorluna.winelm").strip()
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                APPLE_REVOKE_URL,
                data={
                    "client_id": bundle_id,
                    "client_secret": client_secret,
                    "token": refresh_token,
                    "token_type_hint": "refresh_token",
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
        if resp.status_code == 200:
            return True
        logger.warning("Apple token revoke returned HTTP %d", resp.status_code)
        return False
    except Exception:
        logger.exception("Apple token revoke request failed")
        return False


async def delete_supabase_auth_user(user_id: str) -> bool:
    """Deletes the user from Supabase Auth via the Admin API using SUPABASE_SERVICE_ROLE_KEY."""
    base = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    service_key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if not (base and service_key):
        logger.info("Supabase Admin credentials not configured; skipping remote Auth user deletion.")
        return False
    url = f"{base}/auth/v1/admin/users/{user_id}"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.delete(
                url,
                headers={
                    "Authorization": f"Bearer {service_key}",
                    "apikey": service_key,
                },
            )
        if resp.status_code in (200, 204, 404):
            return True
        logger.warning("Supabase Admin user delete returned HTTP %d", resp.status_code)
        return False
    except Exception:
        logger.exception("Supabase Admin user delete failed")
        return False
