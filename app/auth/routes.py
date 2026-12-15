"""Account, Profile, Claim, Export & Deletion API Routes (Phase 1, §3 & §9).

Endpoints:
- GET  /api/v1/me                 — Profile, plan, usage, limits, flags (guest or user)
- PATCH /api/v1/me                — Update display_name, locale, units (user)
- GET  /api/v1/me/export          — Full GDPR JSON export (user, free for all plans)
- DELETE /api/v1/me/account       — Full account deletion + Apple token revoke + Supabase Admin delete (user)
- POST /api/v1/auth/claim         — Atomic guest -> user data migration (user + X-Device-ID)
- POST /api/v1/auth/apple/link    — Exchange Sign in with Apple auth code & store encrypted refresh token (user)
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Depends, Header, Request, Response
from pydantic import BaseModel, Field

from app.auth.apple import (
    delete_supabase_auth_user,
    encrypt_refresh_token,
    exchange_apple_auth_code,
    revoke_apple_refresh_token,
)
from app.auth.deps import Principal, get_principal, require_user
from app.billing.plans import get_feature_flags, get_plan_config
from app.billing.usage import get_usage_snapshot
from app.core.errors import AppError
from app.core.rate_limit import limiter
from app.data.db import SqliteWineDatabase
from app.data.postgres_store import DeviceAlreadyClaimedError

logger = logging.getLogger(__name__)
auth_router = APIRouter()


def _get_db() -> SqliteWineDatabase:
    from app.api.routes import get_db
    return get_db()


def mask_email(email: Optional[str]) -> Optional[str]:
    """Returns a privacy-safe masked email (e.g. i***@example.com) for API responses."""
    if not email or "@" not in email:
        return None
    local, domain = email.split("@", 1)
    if not local:
        return f"***@{domain}"
    return f"{local[0]}***@{domain}"


class MeUserPayload(BaseModel):
    id: str
    display_name: Optional[str] = None
    email_masked: Optional[str] = None
    locale: str = "en"
    units: Literal["metric", "imperial"] = "metric"


class MeResponse(BaseModel):
    user: Optional[MeUserPayload] = None
    plan: Literal["guest", "free", "plus"] = "guest"
    entitlement: Optional[Dict[str, Any]] = None
    usage: Dict[str, Any] = Field(default_factory=dict)
    limits: Dict[str, Any] = Field(default_factory=dict)
    flags: Dict[str, Any] = Field(default_factory=dict)


class ProfilePatchRequest(BaseModel):
    display_name: Optional[str] = Field(default=None, max_length=80)
    locale: Optional[Literal["en", "fr", "pt"]] = None
    units: Optional[Literal["metric", "imperial"]] = None


class ClaimResponse(BaseModel):
    moved_scans: int
    moved_cellar: int
    moved_journal: int
    already_claimed: bool = False


class AppleLinkRequest(BaseModel):
    authorization_code: str = Field(..., min_length=4, max_length=1024)


class AppleLinkResponse(BaseModel):
    linked: bool


def build_me_response(principal: Principal, db: SqliteWineDatabase) -> MeResponse:
    """Builds the unified GET /api/v1/me & POST /api/v1/billing/sync contract (§5.5)."""
    user_payload: Optional[MeUserPayload] = None
    if principal.is_user and principal.user_id:
        profile = db.get_profile(principal.user_id) or db.ensure_profile(principal.user_id, email=principal.email)
        units_val = profile.get("units") if profile.get("units") in ("metric", "imperial") else "metric"
        user_payload = MeUserPayload(
            id=principal.user_id,
            display_name=profile.get("display_name"),
            email_masked=mask_email(profile.get("email") or principal.email),
            locale=profile.get("locale") or "en",
            units=units_val,
        )

    plan_cfg = get_plan_config(principal.plan)
    usage_snap = get_usage_snapshot(db, principal.principal_key, principal.plan)
    return MeResponse(
        user=user_payload,
        plan=principal.plan,
        entitlement=principal.entitlement,
        usage=usage_snap,
        limits={
            "caps": plan_cfg.get("caps") or {},
            "features": plan_cfg.get("features") or {},
        },
        flags=get_feature_flags(),
    )


@auth_router.get("/api/v1/me", response_model=MeResponse, tags=["account"])
@limiter.limit("60/minute")
def get_me(
    request: Request,
    principal: Principal = Depends(get_principal),
    db: SqliteWineDatabase = Depends(_get_db),
):
    """Returns current principal profile, plan summary, usage, limits, and client flags."""
    return build_me_response(principal, db)


@auth_router.patch("/api/v1/me", response_model=MeUserPayload, tags=["account"])
@limiter.limit("30/minute")
def patch_me(
    request: Request,
    body: ProfilePatchRequest,
    principal: Principal = Depends(require_user),
    db: SqliteWineDatabase = Depends(_get_db),
):
    """Updates authenticated user's display name, locale, or temperature/measurement units."""
    updates = body.model_dump(exclude_unset=True)
    if "display_name" in updates and updates["display_name"] is not None:
        updates["display_name"] = updates["display_name"].strip()[:80] or None

    profile = db.update_profile(principal.user_id, updates)  # type: ignore[arg-type]
    if not profile:
        profile = db.ensure_profile(principal.user_id, email=principal.email)  # type: ignore[arg-type]
    units_val = profile.get("units") if profile.get("units") in ("metric", "imperial") else "metric"
    return MeUserPayload(
        id=principal.user_id,  # type: ignore[arg-type]
        display_name=profile.get("display_name"),
        email_masked=mask_email(profile.get("email") or principal.email),
        locale=profile.get("locale") or "en",
        units=units_val,
    )


@auth_router.post("/api/v1/auth/claim", response_model=ClaimResponse, tags=["account"])
@limiter.limit("10/minute")
def claim_guest_data(
    request: Request,
    x_device_id: Optional[str] = Header(default=None),
    principal: Principal = Depends(require_user),
    db: SqliteWineDatabase = Depends(_get_db),
):
    """Atomically transfers guest scans, cellar bottles, and journal entries from X-Device-ID to the signed-in account."""
    if not x_device_id:
        raise AppError(400, "missing_device_id", "X-Device-ID header is required to claim guest data.")
    try:
        dev_uuid = str(uuid.UUID(x_device_id.strip()))
    except ValueError:
        raise AppError(400, "invalid_device_id", "X-Device-ID must be a valid UUID.")

    try:
        result = db.claim_device_data(principal.user_id, dev_uuid)  # type: ignore[arg-type]
    except DeviceAlreadyClaimedError as exc:
        raise AppError(
            409,
            "device_already_claimed",
            "This device's guest data has already been linked to another account.",
        ) from exc

    return ClaimResponse(**result)


@auth_router.post("/api/v1/auth/apple/link", response_model=AppleLinkResponse, tags=["account"])
@limiter.limit("10/minute")
async def link_apple_auth_code(
    request: Request,
    body: AppleLinkRequest,
    principal: Principal = Depends(require_user),
    db: SqliteWineDatabase = Depends(_get_db),
):
    """Exchanges an iOS Sign in with Apple authorization_code and stores the encrypted refresh token for future revocation."""
    refresh_token = await exchange_apple_auth_code(body.authorization_code)
    if not refresh_token:
        return AppleLinkResponse(linked=False)
    try:
        encrypted = encrypt_refresh_token(refresh_token)
        db.set_apple_refresh_token(principal.user_id, encrypted)  # type: ignore[arg-type]
        return AppleLinkResponse(linked=True)
    except Exception:
        logger.exception("Failed to encrypt/store Apple refresh token")
        return AppleLinkResponse(linked=False)


@auth_router.get("/api/v1/me/export", tags=["account"])
@limiter.limit("10/minute")
def export_my_data(
    request: Request,
    principal: Principal = Depends(require_user),
    db: SqliteWineDatabase = Depends(_get_db),
):
    """GDPR data portability export (JSON) — free for all signed-in plans (§3.7)."""
    return db.export_user_data(principal.user_id)  # type: ignore[arg-type]


@auth_router.delete("/api/v1/me/account", status_code=204, tags=["account"])
@limiter.limit("5/minute")
async def delete_my_account(
    request: Request,
    principal: Principal = Depends(require_user),
    db: SqliteWineDatabase = Depends(_get_db),
):
    """Permanently deletes user account data, revokes Apple token (if linked), and removes Supabase Auth user (§3.7)."""
    encrypted_apple_token = db.delete_user_account_data(principal.user_id)  # type: ignore[arg-type]
    if encrypted_apple_token:
        await revoke_apple_refresh_token(encrypted_apple_token)
    await delete_supabase_auth_user(principal.user_id)  # type: ignore[arg-type]
    return Response(status_code=204)
