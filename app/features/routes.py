"""Phase 4 Feature Routes: F08 Tonight, F09 Dish->Styles & F05 Signed Photo Upload URLs (§7 & §9)."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.auth.deps import Principal, require_user
from app.billing.plans import get_plan_config
from app.billing.usage import reserve_quota
from app.core.errors import AppError
from app.core.rate_limit import limiter
from app.data.db import SqliteWineDatabase
from app.features.tonight import list_dish_tags, load_dishes, recommend_for_tonight
from app.storage.photos import (
    ALLOWED_PHOTO_MIMES,
    MAX_PHOTO_BYTES,
    PhotoKind,
    create_signed_upload_url,
)

logger = logging.getLogger(__name__)
features_router = APIRouter()


def _get_db() -> SqliteWineDatabase:
    from app.api.routes import get_db
    return get_db()


class TonightRequest(BaseModel):
    dish_tags: List[str] = Field(..., min_length=1, max_length=3)
    guests: Optional[int] = Field(default=2, ge=1, le=50)
    source: Literal["cellar", "any"] = "cellar"


class PhotoUploadUrlRequest(BaseModel):
    kind: PhotoKind
    content_type: str = Field(..., max_length=64)
    bytes: int = Field(..., ge=1)


@features_router.get("/api/v1/tonight/dishes", tags=["tonight"])
def get_tonight_dishes():
    """Returns the 12 curated dish tags with EN/FR/PT labels."""
    return {"dishes": list_dish_tags()}


@features_router.post("/api/v1/tonight", tags=["tonight"])
@limiter.limit("30/minute")
def post_tonight(
    request: Request,
    body: TonightRequest,
    principal: Principal = Depends(require_user),
    db: SqliteWineDatabase = Depends(_get_db),
):
    """Deterministic wine matcher for tonight's dinner (F08 Cellar -> Dish / F09 Dish -> Styles)."""
    catalog = load_dishes()
    valid_tags = [t for t in body.dish_tags if t in catalog]
    if not valid_tags:
        raise AppError(400, "invalid_dish_tags", "Select at least one valid dish tag.")

    quota_kind = "tonight" if body.source == "cellar" else "pairing"
    res = reserve_quota(db, principal.principal_key, principal.plan, quota_kind)
    if not res.ok:
        raise AppError(
            402,
            "quota_exceeded",
            "You've used your monthly Tonight recommendations.",
            kind=quota_kind,
            plan=principal.plan,
            limit=res.limit,
            used=res.used,
            resets_at=res.resets_at,
            paywall="tonight_teaser",
        )

    bottles: List[Dict[str, Any]] = []
    if body.source == "cellar":
        bottles = db.get_cellar_bottles(
            device_id=principal.device_id,
            user_id=principal.user_id,
            status="in_cellar",
            limit=500,
        )

    recommendation = recommend_for_tonight(
        valid_tags,
        bottles,
        source=body.source,
        free_teaser_only=(principal.plan != "plus"),
    )
    recommendation["quota"] = res.to_quota_dict()
    return recommendation


@features_router.post("/api/v1/photos/upload-url", tags=["photos"])
@limiter.limit("30/minute")
async def post_photo_upload_url(
    request: Request,
    body: PhotoUploadUrlRequest,
    principal: Principal = Depends(require_user),
):
    """Issues a short-lived signed upload URL for private label photos (F05)."""
    plan_cfg = get_plan_config(principal.plan)
    photo_tier = str((plan_cfg.get("features") or {}).get("photos") or "none")

    if photo_tier == "none":
        raise AppError(
            402,
            "feature_locked",
            "Sign in or upgrade to store wine label photos.",
            feature="photos",
            paywall="feature_locked",
        )
    if photo_tier == "thumb" and body.kind != "thumb":
        raise AppError(
            402,
            "feature_locked",
            "Full-resolution front and back label photos are included with WineLM Plus.",
            feature="full_photos",
            paywall="feature_locked",
        )

    if body.content_type not in ALLOWED_PHOTO_MIMES:
        raise AppError(
            415,
            "unsupported_media_type",
            f"Unsupported image type '{body.content_type}'. Use JPEG, WebP, or PNG.",
        )

    if body.bytes > MAX_PHOTO_BYTES:
        raise AppError(
            413,
            "payload_too_large",
            "Label photo must be 3 MB or smaller.",
        )

    return await create_signed_upload_url(
        owner_id=principal.user_id or principal.id,
        kind=body.kind,
        content_type=body.content_type,
    )
