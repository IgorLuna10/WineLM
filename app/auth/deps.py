"""FastAPI Principal & Auth Dependencies (§3.1 & §3.4).

Principal resolution per request:
- Valid Authorization: Bearer <jwt> -> kind="user" (lazy-upserts profile, links optional X-Device-ID).
- Invalid/expired Bearer JWT -> 401 invalid_token.
- Else valid X-Device-ID UUID -> kind="guest" (touches devices row).
- Else -> 400 (malformed X-Device-ID) or 401 auth_required (missing both).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Literal, Optional

from fastapi import Depends, Header, HTTPException

from app.auth.jwt import TokenVerificationError, verify_supabase_jwt
from app.billing.entitlements import resolve_user_entitlement
from app.core.errors import AppError


@dataclass(frozen=True)
class Principal:
    kind: Literal["guest", "user"]
    id: str
    device_id: Optional[str] = None
    user_id: Optional[str] = None
    email: Optional[str] = None
    plan: Literal["guest", "free", "plus"] = "guest"
    entitlement: Optional[dict] = None

    @property
    def principal_key(self) -> str:
        prefix = "u" if self.kind == "user" else "d"
        return f"{prefix}:{self.id}"

    @property
    def is_user(self) -> bool:
        return self.kind == "user"


def _parse_optional_device_id(x_device_id: Optional[str]) -> Optional[str]:
    if not x_device_id:
        return None
    try:
        return str(uuid.UUID(x_device_id.strip()))
    except (ValueError, AttributeError):
        return None


def _get_db_for_auth():
    from app.api.routes import get_db
    return get_db()


def get_principal(
    authorization: Optional[str] = Header(default=None),
    x_device_id: Optional[str] = Header(default=None),
    x_app_version: Optional[str] = Header(default=None),
) -> Principal:
    """Resolves the caller into an authenticated User Principal or Guest Device Principal."""
    db = _get_db_for_auth()

    if authorization and authorization.strip():
        parts = authorization.strip().split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            raise AppError(401, "invalid_token", "Invalid Authorization header format.")
        try:
            claims = verify_supabase_jwt(parts[1].strip())
        except TokenVerificationError as exc:
            raise AppError(401, "invalid_token", str(exc)) from exc

        db.ensure_profile(claims.user_id, email=claims.email)
        dev_uuid = _parse_optional_device_id(x_device_id)
        if dev_uuid:
            db.touch_device(dev_uuid, user_id=claims.user_id, app_version=x_app_version)

        eff_plan, ent_summary = resolve_user_entitlement(db, claims.user_id)
        return Principal(
            kind="user",
            id=claims.user_id,
            device_id=dev_uuid,
            user_id=claims.user_id,
            email=claims.email,
            plan=eff_plan,
            entitlement=ent_summary,
        )

    if x_device_id is not None:
        dev_uuid = _parse_optional_device_id(x_device_id)
        if not dev_uuid:
            raise HTTPException(status_code=400, detail="Invalid or missing X-Device-ID header.")
        db.touch_device(dev_uuid, app_version=x_app_version)
        return Principal(
            kind="guest",
            id=dev_uuid,
            device_id=dev_uuid,
            user_id=None,
            email=None,
            plan="guest",
        )

    raise AppError(
        401,
        "auth_required",
        "Sign in or provide a valid X-Device-ID header.",
        reason="missing_credentials",
    )


def require_user(principal: Principal = Depends(get_principal)) -> Principal:
    """Requires an authenticated Supabase user (rejects guests with 401 auth_required)."""
    if not principal.is_user or not principal.user_id:
        raise AppError(
            401,
            "auth_required",
            "Create a free account or sign in to use this feature.",
            reason="account_required",
        )
    return principal


def require_plan(required: Literal["free", "plus"]):
    """Dependency factory enforcing minimum subscription plan (wired to entitlements in Phase 2)."""
    rank = {"guest": 0, "free": 1, "plus": 2}

    def _checker(principal: Principal = Depends(require_user)) -> Principal:
        if rank.get(principal.plan, 0) < rank[required]:
            raise AppError(
                402,
                "feature_locked",
                f"This feature requires WineLM {required.capitalize()}.",
                feature=required,
            )
        return principal

    return _checker
