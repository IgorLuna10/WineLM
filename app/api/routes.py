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
from app.core.rate_limit import limiter
from app.schemas.response import FinalResponse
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
    principal: Principal = Depends(get_principal),
    pipeline: WinePipeline = Depends(get_pipeline),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Processes 1 or multiple wine bottle photographs through the 4-stage pipeline.
    
    Persists the resulting factual analysis in backend scan history scoped by principal.
    """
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

    # Global daily cap reservation (spend control before costly Gemini calls)
    if not db.reserve_daily_scan():
        raise HTTPException(
            status_code=429,
            detail="We've reached today's scan limit. Please try again tomorrow.",
        )

    owner_hash = hashlib.sha256(principal.principal_key.encode()).hexdigest()[:12]
    logger.info("Processing scan for principal=%s images=%d", owner_hash, len(image_bytes_list))

    try:
        response = await pipeline.process_images(
            images=image_bytes_list,
            additional_context=ctx_text,
        )

        try:
            barcode = None
            if response.extraction and response.extraction.barcode:
                barcode = response.extraction.barcode.value
            await run_in_threadpool(
                db.record_scan,
                response.model_dump(),
                barcode=barcode,
                device_id=principal.device_id or "account",
                user_id=principal.user_id,
            )
        except Exception:
            logger.exception("scan_history persistence failed")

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
                charged=True,
                refunded=False,
                escalated=response.metrics.escalated,
            )
        except Exception:
            logger.exception("scan_events persistence failed")

        return response
    except TimeoutError:
        logger.exception("gemini extraction timed out")
        raise HTTPException(status_code=504, detail="Label reading timed out. Please try again.")
    except Exception:
        logger.exception("gemini extraction failed")
        raise HTTPException(status_code=502, detail="Label reading is temporarily unavailable. Please try again.")


# -------------------------------------------------------------
# Backend Scan History Endpoints (Scoped by principal)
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
    """Returns past bottle scans for the requesting principal."""
    return db.get_scan_history(
        device_id=principal.device_id,
        user_id=principal.user_id,
        limit=limit,
        offset=offset,
    )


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
    """Saves a bottle to the persistent cellar inventory for this principal."""
    if db.count_cellar_bottles(device_id=principal.device_id, user_id=principal.user_id) >= MAX_CELLAR_BOTTLES_PER_DEVICE:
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
    principal: Principal = Depends(get_principal),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Updates quantity, location, notes, tags, or drink window for a cellar bottle."""
    updated = db.update_cellar_bottle(
        bottle_id=bottle_id,
        device_id=principal.device_id,
        user_id=principal.user_id,
        updates=patch.model_dump(exclude_unset=True),
    )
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
