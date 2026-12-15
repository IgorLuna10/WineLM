"""Supabase JWT verification via JWKS (with pinned algorithms & strict claim checks, §3.4 & §11.2).

Security invariants:
- Never accept `alg: none`.
- Asymmetric JWKS verification pins algorithms to ES256 / RS256 / EdDSA (matching the JWK).
- Legacy HS256 secret is accepted ONLY when SUPABASE_JWT_SECRET is explicitly set and JWKS is unset.
- Validates `aud` ("authenticated"), `iss` ("{SUPABASE_URL}/auth/v1"), `exp` (30s leeway), and UUID `sub`.
- Ignores any untrusted `role` claims in the token payload.
"""

from __future__ import annotations

import logging
import os
import uuid
from dataclasses import dataclass
from typing import Any, Dict, Optional

import jwt
from jwt import InvalidTokenError, PyJWKClient

logger = logging.getLogger(__name__)

ALLOWED_ASYMMETRIC_ALGS = ("ES256", "RS256", "EdDSA")
LEEWAY_SECONDS = 30

_jwks_client_cache: Dict[str, PyJWKClient] = {}


class TokenVerificationError(Exception):
    """Raised when a Bearer JWT is malformed, expired, tampered, or untrusted."""


@dataclass(frozen=True)
class VerifiedClaims:
    user_id: str
    email: Optional[str] = None
    provider: Optional[str] = None


def _get_jwks_client(jwks_url: str) -> PyJWKClient:
    client = _jwks_client_cache.get(jwks_url)
    if client is None:
        client = PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)
        _jwks_client_cache[jwks_url] = client
    return client


def _resolve_jwks_url() -> Optional[str]:
    explicit = (os.getenv("SUPABASE_JWKS_URL") or "").strip()
    if explicit:
        return explicit
    base = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    if base:
        return f"{base}/auth/v1/.well-known/jwks.json"
    return None


def _resolve_expected_issuer() -> Optional[str]:
    explicit = (os.getenv("SUPABASE_JWT_ISSUER") or "").strip()
    if explicit:
        return explicit
    base = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    if base:
        return f"{base}/auth/v1"
    return None


def verify_supabase_jwt(
    token: str,
    *,
    jwks_client: Optional[PyJWKClient] = None,
    jwks_url: Optional[str] = None,
    expected_issuer: Optional[str] = None,
    expected_audience: str = "authenticated",
    hs256_secret: Optional[str] = None,
) -> VerifiedClaims:
    """Verifies a Supabase access token and returns sanitized VerifiedClaims."""
    if not token or not token.strip():
        raise TokenVerificationError("Empty bearer token.")

    try:
        unverified_header = jwt.get_unverified_header(token)
    except InvalidTokenError as exc:
        raise TokenVerificationError("Malformed JWT header.") from exc

    alg = str(unverified_header.get("alg") or "")
    if not alg or alg.lower() == "none":
        raise TokenVerificationError("Rejected unsigned JWT.")

    issuer = expected_issuer if expected_issuer is not None else _resolve_expected_issuer()
    resolved_jwks_url = jwks_url if jwks_url is not None else _resolve_jwks_url()
    legacy_secret = hs256_secret if hs256_secret is not None else (os.getenv("SUPABASE_JWT_SECRET") or "").strip()

    options: Dict[str, Any] = {
        "require": ["sub", "exp", "aud"],
        "verify_signature": True,
        "verify_exp": True,
        "verify_aud": True,
        "verify_iss": bool(issuer),
    }

    try:
        if jwks_client is not None or resolved_jwks_url:
            if alg not in ALLOWED_ASYMMETRIC_ALGS:
                raise TokenVerificationError(f"Unsupported JWT algorithm '{alg}' for JWKS verification.")
            client = jwks_client or _get_jwks_client(resolved_jwks_url)  # type: ignore[arg-type]
            signing_key = client.get_signing_key_from_jwt(token)
            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=[alg],
                audience=expected_audience,
                issuer=issuer,
                leeway=LEEWAY_SECONDS,
                options=options,
            )
        elif legacy_secret:
            if alg != "HS256":
                raise TokenVerificationError(f"Unsupported JWT algorithm '{alg}' for HS256 verification.")
            payload = jwt.decode(
                token,
                legacy_secret,
                algorithms=["HS256"],
                audience=expected_audience,
                issuer=issuer,
                leeway=LEEWAY_SECONDS,
                options=options,
            )
        else:
            raise TokenVerificationError("Authentication verifier is not configured.")
    except TokenVerificationError:
        raise
    except Exception as exc:
        raise TokenVerificationError("Invalid or expired authentication token.") from exc

    raw_sub = str(payload.get("sub") or "").strip()
    try:
        user_id = str(uuid.UUID(raw_sub))
    except ValueError as exc:
        raise TokenVerificationError("Token subject is not a valid UUID.") from exc

    email_val = payload.get("email")
    email = str(email_val).strip().lower() if isinstance(email_val, str) and email_val.strip() else None
    app_meta = payload.get("app_metadata") or {}
    provider = str(app_meta.get("provider")) if isinstance(app_meta, dict) and app_meta.get("provider") else None

    return VerifiedClaims(user_id=user_id, email=email, provider=provider)
