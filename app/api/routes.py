"""FastAPI routes for wine bottle explanation, knowledge retrieval, and cellar holding.

Endpoints:
- POST /api/v1/explain: Upload bottle image(s) -> returns FinalResponse & persists to scan_history
- GET /api/v1/history: List past scans for the current device
- GET /api/v1/history/{scan_id}: Retrieve full past scan response for the current device
- GET /api/v1/cellar: List saved bottles in device cellar
- POST /api/v1/cellar: Add/save bottle to device cellar
- DELETE /api/v1/cellar/{id}: Remove bottle from device cellar
- GET /api/v1/wines/search: Search canonical database candidates
- GET /api/v1/wines/barcode/{barcode}: Instant barcode lookup
- GET /api/v1/wines/{wine_id}: Get canonical wine by ID
- GET /health: Healthcheck and component status
"""

import hashlib
import io
import logging
import os
import uuid
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends, Query, Header, Request, Response
from fastapi.concurrency import run_in_threadpool
from PIL import Image

from app.auth.deps import Principal, get_principal
from app.billing.plans import get_feature_flags, get_plan_config, guest_cellar_requires_auth
from app.billing.usage import (
    ReserveResult,
    can_refund_unidentified,
    get_usage_snapshot,
    is_spend_circuit_open,
    release_quota,
    reserve_quota,
)
from app.core.errors import AppError
from app.core.rate_limit import limiter
from app.schemas.response import FinalResponse, QuotaMeta, ResponseMeta
from app.schemas.cellar import (
    CellarBottleCreate,
    CellarBottleUpdate,
    CellarBottleResponse,
    CellarStatsResponse,
    ConsumeBottleRequest,
    ConsumeBottleResponse,
    JournalEntryResponse,
    ScanHistoryItem,
)
from app.pipeline.orchestrator import WinePipeline
from app.data.db import SqliteWineDatabase
from app.data.postgres_store import RevisionConflictError

logger = logging.getLogger(__name__)
router = APIRouter()

# Default singleton pipeline instance and database instance
_pipeline_instance: Optional[WinePipeline] = None
_db_instance: Optional[SqliteWineDatabase] = None

MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(8 * 1024 * 1024)))
MAX_TOTAL_UPLOAD_BYTES = int(os.getenv("MAX_TOTAL_UPLOAD_BYTES", str(16 * 1024 * 1024)))
MAX_UPLOAD_FILES = 3
MAX_IMAGE_PIXELS = 25_000_000
MAX_ADDITIONAL_CONTEXT_LEN = 200
MAX_CELLAR_BOTTLES_PER_DEVICE = int(os.getenv("MAX_CELLAR_BOTTLES", "500"))
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/heic", "image/webp"}
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS


def looks_like_image(data: bytes) -> bool:
    """Validates binary magic bytes for supported image formats."""
    if data.startswith(b"\xff\xd8\xff"):                      # JPEG
        return True
    if data.startswith(b"\x89PNG\r\n\x1a\n"):                 # PNG
        return True
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":         # WebP
        return True
    if data[4:8] == b"ftyp" and data[8:12] in (b"heic", b"heix", b"mif1", b"msf1"):  # HEIC
        return True
    return False


def get_pipeline() -> WinePipeline:
    global _pipeline_instance
    if _pipeline_instance is None:
        _pipeline_instance = WinePipeline()
    return _pipeline_instance


def get_db() -> SqliteWineDatabase:
    global _db_instance
    if _db_instance is None:
        _db_instance = SqliteWineDatabase()
    return _db_instance


def device_id(x_device_id: str = Header(..., description="Unique client device UUID")) -> str:
    """Validates and returns normalized device UUID from X-Device-ID header."""
    try:
        return str(uuid.UUID(x_device_id.strip()))
    except (ValueError, AttributeError):
        raise HTTPException(status_code=400, detail="Invalid or missing X-Device-ID header.")


async def read_limited(f: UploadFile, max_bytes: int = MAX_UPLOAD_BYTES) -> bytes:
    """Validates MIME type, enforces byte limits, magic bytes, and pixel ceiling."""
    if f.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported image type '{f.content_type}'. Allowed types: {', '.join(sorted(ALLOWED_TYPES))}",
        )
    cap = min(MAX_UPLOAD_BYTES, max_bytes)
    if cap <= 0:
        raise HTTPException(status_code=413, detail="Total upload size exceeds limit.")
    data = await f.read(cap + 1)
    if len(data) > cap:
        raise HTTPException(status_code=413, detail=f"Image file '{f.filename}' exceeds size limit.")
    if len(data) == 0:
        raise HTTPException(status_code=400, detail=f"Uploaded file '{f.filename}' is empty.")
    if not looks_like_image(data):
        raise HTTPException(status_code=415, detail="That file is not a supported image.")

    # Header-only pixel dimension check to block decompression bombs before Gemini/Pillow resize
    if not (data[4:8] == b"ftyp" and data[8:12] in (b"heic", b"heix", b"mif1", b"msf1")):
        try:
            with Image.open(io.BytesIO(data)) as img:
                w, h = img.size
                if w * h > MAX_IMAGE_PIXELS:
                    raise HTTPException(status_code=413, detail="Image resolution is too large.")
        except HTTPException:
            raise
        except Image.DecompressionBombError:
            raise HTTPException(status_code=413, detail="Image resolution is too large.")
        except Exception:
            # Allow graceful pass-through if header cannot be parsed cleanly here
            pass

    return data


@router.get("/health", tags=["system"])
def health_check():
    """Health check verifying pipeline readiness."""
    return {
        "status": "healthy",
        "service": "WineLM Explanation Pipeline",
        "phase": 2,
        "features": {
            "hallucination_control": "strict",
            "confidence_tiers": ["identified_wine", "identified_style", "unidentified"],
            "ratings_enabled": False,
            "social_features": False,
            "device_scoping": True,
            "rate_limiting": True,
        }
    }


@router.post("/api/v1/explain", response_model=FinalResponse, tags=["explanation"])
@limiter.limit("10/minute;100/day")
async def explain_wine(
    request: Request,
    files: List[UploadFile] = File(default=[], description="One or more wine bottle images (e.g. front + back label)"),
    file: Optional[UploadFile] = File(default=None, description="Single image upload fallback"),
    additional_context: Optional[str] = Form(default="", description="Optional hint (e.g. 'Front label' or 'Back label')"),
    refine_of: Optional[str] = Form(default=None, description="Optional recent scan_id to refine with a back label without extra charge"),
    x_idempotency_key: Optional[str] = Header(default=None),
    principal: Principal = Depends(get_principal),
    pipeline: WinePipeline = Depends(get_pipeline),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Processes 1 or multiple wine bottle photographs through the 4-stage pipeline.
    
    Enforces kill switches, spend circuit breaker, idempotent replay, refine_of,
    atomic per-plan quotas, and persists scan_history + scan_events.
    """
    flags = get_feature_flags()
    if not flags.get("scans_enabled", True):
        raise AppError(503, "busy", "Scanning is temporarily paused. Please try again shortly.", retry_after=300)

    upload_list: List[UploadFile] = []
    if files:
        upload_list.extend(files)
    if file:
        upload_list.append(file)

    if not upload_list:
        raise HTTPException(status_code=400, detail="At least one image file must be uploaded.")
    if len(upload_list) > MAX_UPLOAD_FILES:
        raise HTTPException(
            status_code=400,
            detail=f"You can upload at most {MAX_UPLOAD_FILES} photos per scan.",
        )

    ctx_text = (additional_context or "").strip()
    if len(ctx_text) > MAX_ADDITIONAL_CONTEXT_LEN:
        raise HTTPException(
            status_code=400,
            detail=f"Additional context must be {MAX_ADDITIONAL_CONTEXT_LEN} characters or fewer.",
        )

    image_bytes_list: List[bytes] = []
    remaining_total = MAX_TOTAL_UPLOAD_BYTES
    for f in upload_list:
        b = await read_limited(f, max_bytes=remaining_total)
        remaining_total -= len(b)
        image_bytes_list.append(b)

    # 1. Idempotency replay (10-minute cache, no extra charge §3.8 & §5.3)
    idem_key = (x_idempotency_key or "").strip()[:128] or None
    if idem_key:
        cached = await run_in_threadpool(db.get_idempotent_response, principal.principal_key, idem_key)
        if cached:
            return FinalResponse.model_validate(cached)

    # 2. Spend circuit breaker (§2.6: non-Plus blocked at 80%, Plus until 100%)
    if await run_in_threadpool(is_spend_circuit_open, db, principal.plan):
        raise AppError(
            503,
            "busy",
            "WineLM is experiencing high demand right now. Please try again soon.",
            retry_after=120,
        )

    # 3. Global daily cap circuit breaker
    if not db.reserve_daily_scan():
        raise HTTPException(
            status_code=429,
            detail="We've reached today's scan limit. Please try again tomorrow.",
        )

    # 4. Refine check (<15 min, same principal, not already refined -> skip quota charge §5.3)
    clean_refine_of = (refine_of or "").strip()[:64] or None
    is_free_refine = False
    if clean_refine_of:
        is_free_refine = await run_in_threadpool(
            db.is_scan_refinable,
            clean_refine_of,
            principal.principal_key,
            principal.device_id,
            principal.user_id,
        )

    # 5. Atomic per-plan quota reservation (§5.2)
    reservation: Optional[ReserveResult] = None
    if not is_free_refine:
        reservation = await run_in_threadpool(
            reserve_quota,
            db,
            principal.principal_key,
            principal.plan,
            "scan",
        )
        if not reservation.ok:
            raise AppError(
                402,
                "quota_exceeded",
                "You've reached your scan limit for this period.",
                kind="scan",
                plan=principal.plan,
                limit=reservation.limit,
                used=reservation.used,
                resets_at=reservation.resets_at,
                paywall="quota_scan",
            )

    owner_hash = hashlib.sha256(principal.principal_key.encode()).hexdigest()[:12]
    logger.info("Processing scan for principal=%s plan=%s images=%d", owner_hash, principal.plan, len(image_bytes_list))

    try:
        response = await pipeline.process_images(
            images=image_bytes_list,
            additional_context=ctx_text,
        )

        # 6. Refund unidentified results up to 3/day per principal (§2.2 & §5.7)
        refunded = False
        if (
            reservation is not None
            and response.summary.tier.value == "unidentified"
            and await run_in_threadpool(can_refund_unidentified, db, principal.principal_key)
        ):
            new_used = await run_in_threadpool(
                release_quota, db, principal.principal_key, "scan", reservation.period_key
            )
            refunded = True
            quota_meta = QuotaMeta(
                plan=reservation.plan,
                used=new_used,
                limit=reservation.limit,
                remaining=max(0, reservation.limit - new_used),
                resets_at=reservation.resets_at,
                soft_fallback=reservation.soft_fallback,
            )
        elif reservation is not None:
            quota_meta = QuotaMeta(**reservation.to_quota_dict())
        else:
            snap = await run_in_threadpool(get_usage_snapshot, db, principal.principal_key, principal.plan)
            scan_snap = snap.get("scan") or {"used": 0, "limit": 0, "remaining": 0, "resets_at": None, "soft_fallback": False}
            quota_meta = QuotaMeta(plan=principal.plan, **scan_snap)

        scan_id: Optional[str] = None
        try:
            barcode = None
            if response.extraction and response.extraction.barcode:
                barcode = response.extraction.barcode.value
            scan_id = await run_in_threadpool(
                db.record_scan,
                response.model_dump(mode="json"),
                barcode=barcode,
                device_id=principal.device_id or "account",
                user_id=principal.user_id,
            )
        except Exception:
            logger.exception("scan_history persistence failed")

        response.meta = ResponseMeta(scan_id=scan_id, quota=quota_meta)

        if idem_key:
            try:
                await run_in_threadpool(
                    db.save_idempotent_response,
                    principal.principal_key,
                    idem_key,
                    scan_id,
                    response.model_dump(mode="json"),
                )
            except Exception:
                logger.exception("idempotency persistence failed")

        try:
            await run_in_threadpool(
                db.record_scan_event,
                principal.principal_key,
                model=response.metrics.model_used,
                photos=len(image_bytes_list),
                prompt_tokens=response.metrics.prompt_tokens,
                output_tokens=response.metrics.output_tokens,
                latency_ms=response.metrics.total_pipeline_ms,
                cost_usd=response.metrics.estimated_cost_usd,
                tier=response.summary.tier.value,
                charged=not is_free_refine and not refunded,
                refunded=refunded,
                idempotency_key=idem_key,
                refine_of=clean_refine_of if is_free_refine else None,
                escalated=response.metrics.escalated,
            )
        except Exception:
            logger.exception("scan_events persistence failed")

        return response
    except TimeoutError:
        if reservation is not None:
            await run_in_threadpool(release_quota, db, principal.principal_key, "scan", reservation.period_key)
        logger.exception("gemini extraction timed out")
        raise HTTPException(status_code=504, detail="Label reading timed out. Please try again.")
    except Exception:
        if reservation is not None:
            await run_in_threadpool(release_quota, db, principal.principal_key, "scan", reservation.period_key)
        logger.exception("gemini extraction failed")
        raise HTTPException(status_code=502, detail="Label reading is temporarily unavailable. Please try again.")


# -------------------------------------------------------------
# Backend Scan History Endpoints (Scoped by principal + plan locking §5.6)
# -------------------------------------------------------------
@router.get("/api/v1/history", response_model=List[ScanHistoryItem], tags=["history"])
@limiter.limit("60/minute")
def get_history(
    request: Request,
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    principal: Principal = Depends(get_principal),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Returns past bottle scans for the requesting principal, marking rows past plan cap as locked."""
    rows = db.get_scan_history(
        device_id=principal.device_id,
        user_id=principal.user_id,
        limit=limit,
        offset=offset,
    )
    visible_cap = int((get_plan_config(principal.plan).get("caps") or {}).get("history_visible", 25))
    out: List[Dict[str, Any]] = []
    for idx, row in enumerate(rows):
        rank = offset + idx
        if rank >= visible_cap:
            out.append(
                {
                    "id": row["id"],
                    "created_at": row["created_at"],
                    "barcode": None,
                    "canonical_producer": None,
                    "canonical_wine_name": None,
                    "vintage": row.get("vintage"),
                    "tier": row.get("tier"),
                    "headline": "Locked scan",
                    "locked": True,
                }
            )
        else:
            item = dict(row)
            item["locked"] = False
            out.append(item)
    return out


@router.get("/api/v1/history/{scan_id}", tags=["history"])
@limiter.limit("60/minute")
def get_history_detail(
    request: Request,
    scan_id: str,
    principal: Principal = Depends(get_principal),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Returns complete factual payload for a past scan belonging to the principal."""
    scan = db.get_scan_by_id(scan_id, device_id=principal.device_id, user_id=principal.user_id)
    if not scan:
        raise HTTPException(status_code=404, detail=f"Scan '{scan_id}' not found.")

    visible_cap = int((get_plan_config(principal.plan).get("caps") or {}).get("history_visible", 25))
    visible_rows = db.get_scan_history(
        device_id=principal.device_id,
        user_id=principal.user_id,
        limit=visible_cap,
        offset=0,
    )
    if all(r["id"] != scan_id for r in visible_rows):
        raise AppError(
            402,
            "feature_locked",
            "Upgrade to WineLM Plus to view older scans in your history.",
            feature="history_locked",
            paywall="history_locked",
        )
    return scan


# -------------------------------------------------------------
# Backend Cellar 2.0 & Private Journal Endpoints (Scoped by principal)
# -------------------------------------------------------------
@router.get("/api/v1/cellar/stats", response_model=CellarStatsResponse, tags=["cellar"])
@limiter.limit("60/minute")
def get_cellar_stats(
    request: Request,
    principal: Principal = Depends(get_principal),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Returns aggregated cellar counts by wine type and drink-window status."""
    return db.get_cellar_stats(device_id=principal.device_id, user_id=principal.user_id)


@router.get("/api/v1/cellar", response_model=List[CellarBottleResponse], tags=["cellar"])
@limiter.limit("60/minute")
def get_cellar(
    request: Request,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    status: Optional[str] = Query(default=None, pattern="^(all|in_cellar|consumed|wishlist)$"),
    drink_status: Optional[str] = Query(default=None, pattern="^(all|young|ready|peak|past|unknown)$"),
    q: Optional[str] = Query(default=None, max_length=100),
    principal: Principal = Depends(get_principal),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Returns wine bottles held in the cellar inventory."""
    return db.get_cellar_bottles(
        device_id=principal.device_id,
        user_id=principal.user_id,
        limit=limit,
        offset=offset,
        status=status,
        drink_status=drink_status,
        q=q,
    )


@router.post("/api/v1/cellar", response_model=CellarBottleResponse, tags=["cellar"])
@limiter.limit("30/minute")
def add_bottle_to_cellar(
    request: Request,
    bottle: CellarBottleCreate,
    principal: Principal = Depends(get_principal),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Saves a bottle to the persistent cellar inventory enforcing per-plan caps."""
    if not principal.is_user and guest_cellar_requires_auth():
        raise AppError(
            401,
            "auth_required",
            "Save this bottle. Create a free account to keep your cellar safe and in sync.",
            reason="save_cellar",
        )

    current_count = db.count_cellar_bottles(device_id=principal.device_id, user_id=principal.user_id)
    if principal.is_user:
        plan_cap = int((get_plan_config(principal.plan).get("caps") or {}).get("cellar_max", 25))
        if current_count >= plan_cap:
            raise AppError(
                402,
                "cellar_limit",
                f"Your cellar is full ({current_count} of {plan_cap}). Plus has no limit.",
                limit=plan_cap,
                count=current_count,
                paywall="cellar_limit",
            )
    elif current_count >= MAX_CELLAR_BOTTLES_PER_DEVICE:
        raise HTTPException(
            status_code=403,
            detail="Cellar bottle limit reached for this device.",
        )

    return db.add_cellar_bottle(
        bottle.model_dump(),
        device_id=principal.device_id or "account",
        user_id=principal.user_id,
    )


@router.patch("/api/v1/cellar/{bottle_id}", response_model=CellarBottleResponse, tags=["cellar"])
@limiter.limit("30/minute")
def update_bottle_in_cellar(
    request: Request,
    bottle_id: str,
    patch: CellarBottleUpdate,
    if_match: Optional[str] = Header(default=None),
    principal: Principal = Depends(get_principal),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Updates cellar bottle fields with optional If-Match optimistic rev check (§F04)."""
    expected_rev: Optional[int] = None
    if if_match is not None and if_match.strip():
        raw_rev = if_match.strip().strip('"').lstrip("W/").strip('"')
        try:
            expected_rev = int(raw_rev)
        except ValueError:
            raise AppError(400, "invalid_if_match", "If-Match header must be an integer revision.")

    try:
        updated = db.update_cellar_bottle(
            bottle_id=bottle_id,
            device_id=principal.device_id,
            user_id=principal.user_id,
            updates=patch.model_dump(exclude_unset=True),
            expected_rev=expected_rev,
        )
    except RevisionConflictError as exc:
        raise AppError(
            409,
            "conflict",
            "This bottle was updated elsewhere. Refresh and try again.",
            rev=exc.current_rev,
        ) from exc

    if not updated:
        raise HTTPException(status_code=404, detail=f"Bottle '{bottle_id}' not found in cellar.")
    return updated


@router.post("/api/v1/cellar/{bottle_id}/consume", response_model=ConsumeBottleResponse, tags=["cellar"])
@limiter.limit("30/minute")
def consume_bottle_in_cellar(
    request: Request,
    bottle_id: str,
    body: ConsumeBottleRequest,
    principal: Principal = Depends(get_principal),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Marks bottle(s) as opened, decrementing stock and optionally saving a private tasting note."""
    result = db.consume_cellar_bottle(
        bottle_id=bottle_id,
        device_id=principal.device_id,
        user_id=principal.user_id,
        quantity=body.quantity,
        note=body.note,
        occasion=body.occasion,
        rating_private=body.rating_private,
    )
    if not result:
        raise HTTPException(status_code=404, detail=f"Bottle '{bottle_id}' not found in cellar.")
    return result


@router.delete("/api/v1/cellar/{bottle_id}", tags=["cellar"])
@limiter.limit("30/minute")
def delete_bottle_from_cellar(
    request: Request,
    bottle_id: str,
    principal: Principal = Depends(get_principal),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Removes a bottle from the cellar inventory."""
    success = db.delete_cellar_bottle(bottle_id, device_id=principal.device_id, user_id=principal.user_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Bottle '{bottle_id}' not found in cellar.")
    return {"status": "deleted", "bottle_id": bottle_id}


@router.get("/api/v1/journal", response_model=List[JournalEntryResponse], tags=["journal"])
@limiter.limit("60/minute")
def get_journal(
    request: Request,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    principal: Principal = Depends(get_principal),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Returns private tasting journal entries for the requesting principal."""
    return db.get_journal_entries(
        device_id=principal.device_id,
        user_id=principal.user_id,
        limit=limit,
        offset=offset,
    )


@router.delete("/api/v1/journal/{entry_id}", tags=["journal"])
@limiter.limit("30/minute")
def delete_journal_entry(
    request: Request,
    entry_id: str,
    principal: Principal = Depends(get_principal),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Deletes a private tasting journal entry owned by this principal."""
    if not db.delete_journal_entry(entry_id, device_id=principal.device_id, user_id=principal.user_id):
        raise HTTPException(status_code=404, detail=f"Journal entry '{entry_id}' not found.")
    return {"status": "deleted", "entry_id": entry_id}


# -------------------------------------------------------------
# Privacy / Data Deletion Endpoints (GDPR & App Store compliance)
# -------------------------------------------------------------
@router.delete("/api/v1/me", status_code=204, tags=["privacy"])
@limiter.limit("10/minute")
def delete_my_data(
    request: Request,
    dev_id: str = Depends(device_id),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Deletes all scan history and cellar data for the calling device."""
    db.delete_device_data(device_id=dev_id)
    return Response(status_code=204)


# -------------------------------------------------------------
# Canonical Database Query Endpoints (Read-only Catalog)
# -------------------------------------------------------------
@router.get("/api/v1/wines/search", tags=["wines"])
@limiter.limit("60/minute")
def search_wines(
    request: Request,
    q: str = Query(..., min_length=2, max_length=100, description="Search query string"),
    limit: int = Query(default=20, ge=1, le=50),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Searches canonical wine records using FTS5 full-text search."""
    return db.search_candidates(query=q, limit=limit)


@router.get("/api/v1/wines/barcode/{barcode}", tags=["wines"])
def get_wine_by_barcode(
    barcode: str,
    db: SqliteWineDatabase = Depends(get_db),
):
    """Instant lookup of wine facts by EAN-13 barcode."""
    wine = db.get_by_barcode(barcode)
    if not wine:
        raise HTTPException(status_code=404, detail=f"No wine found with barcode '{barcode}'.")
    return wine


@router.get("/api/v1/wines/{wine_id}", tags=["wines"])
def get_wine_by_id(
    wine_id: str,
    db: SqliteWineDatabase = Depends(get_db),
):
    """Retrieves canonical wine information by its unique ID."""
    wine = db.get_by_id(wine_id)
    if not wine:
        raise HTTPException(status_code=404, detail=f"No wine found with ID '{wine_id}'.")
    return wine
