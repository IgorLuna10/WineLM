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
import logging
import uuid
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends, Query, Header, Request, Response
from fastapi.concurrency import run_in_threadpool
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.schemas.response import FinalResponse
from app.schemas.cellar import CellarBottleCreate, CellarBottleResponse, ScanHistoryItem
from app.pipeline.orchestrator import WinePipeline
from app.data.db import SqliteWineDatabase

logger = logging.getLogger(__name__)
router = APIRouter()


def client_ip(request: Request) -> str:
    """Uses X-Forwarded-For, Fly-Client-IP, or remote address to avoid proxy rate-limit sharing."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.headers.get("fly-client-ip") or get_remote_address(request)


limiter = Limiter(key_func=client_ip)

# Default singleton pipeline instance and database instance
_pipeline_instance: Optional[WinePipeline] = None
_db_instance: Optional[SqliteWineDatabase] = None

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/heic", "image/webp"}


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


async def read_limited(f: UploadFile) -> bytes:
    """Validates MIME type, enforces MAX_UPLOAD_BYTES, and verifies magic bytes on uploaded files."""
    if f.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported image type '{f.content_type}'. Allowed types: {', '.join(sorted(ALLOWED_TYPES))}",
        )
    data = await f.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"Image file '{f.filename}' exceeds 8MB limit.")
    if len(data) == 0:
        raise HTTPException(status_code=400, detail=f"Uploaded file '{f.filename}' is empty.")
    if not looks_like_image(data):
        raise HTTPException(status_code=415, detail="That file is not a supported image.")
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
    dev_id: str = Depends(device_id),
    pipeline: WinePipeline = Depends(get_pipeline),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Processes 1 or multiple wine bottle photographs through the 4-stage pipeline.
    
    Persists the resulting factual analysis in backend scan history scoped by device_id.
    """
    upload_list: List[UploadFile] = []
    if files:
        upload_list.extend(files)
    if file:
        upload_list.append(file)

    if not upload_list:
        raise HTTPException(status_code=400, detail="At least one image file must be uploaded.")

    image_bytes_list: List[bytes] = []
    for f in upload_list:
        b = await read_limited(f)
        image_bytes_list.append(b)

    # Global daily cap reservation (spend control before costly Gemini calls)
    if not db.reserve_daily_scan():
        raise HTTPException(
            status_code=429,
            detail="We've reached today's scan limit. Please try again tomorrow.",
        )

    dev_hash = hashlib.sha256(dev_id.encode()).hexdigest()[:12]
    logger.info("Processing scan for device=%s images=%d", dev_hash, len(image_bytes_list))

    try:
        response = await pipeline.process_images(
            images=image_bytes_list,
            additional_context=additional_context or "",
        )

        try:
            barcode = None
            if response.extraction and response.extraction.barcode:
                barcode = response.extraction.barcode.value
            await run_in_threadpool(db.record_scan, response.model_dump(), barcode=barcode, device_id=dev_id)
        except Exception:
            logger.exception("scan_history persistence failed")

        return response
    except TimeoutError:
        logger.exception("gemini extraction timed out")
        raise HTTPException(status_code=504, detail="Label reading timed out. Please try again.")
    except Exception:
        logger.exception("gemini extraction failed")
        raise HTTPException(status_code=502, detail="Label reading is temporarily unavailable. Please try again.")


# -------------------------------------------------------------
# Backend Scan History Endpoints (Scoped by device_id)
# -------------------------------------------------------------
@router.get("/api/v1/history", response_model=List[ScanHistoryItem], tags=["history"])
def get_history(
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    dev_id: str = Depends(device_id),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Returns past bottle scans for the requesting device."""
    return db.get_scan_history(device_id=dev_id, limit=limit, offset=offset)


@router.get("/api/v1/history/{scan_id}", tags=["history"])
def get_history_detail(
    scan_id: str,
    dev_id: str = Depends(device_id),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Returns complete factual payload for a past scan belonging to the device."""
    scan = db.get_scan_by_id(scan_id, device_id=dev_id)
    if not scan:
        raise HTTPException(status_code=404, detail=f"Scan '{scan_id}' not found.")
    return scan


# -------------------------------------------------------------
# Backend Cellar Management Endpoints (Scoped by device_id)
# -------------------------------------------------------------
@router.get("/api/v1/cellar", response_model=List[CellarBottleResponse], tags=["cellar"])
def get_cellar(
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    dev_id: str = Depends(device_id),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Returns wine bottles held in the device cellar inventory."""
    return db.get_cellar_bottles(device_id=dev_id, limit=limit, offset=offset)


@router.post("/api/v1/cellar", response_model=CellarBottleResponse, tags=["cellar"])
def add_bottle_to_cellar(
    bottle: CellarBottleCreate,
    dev_id: str = Depends(device_id),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Saves a bottle to the persistent cellar inventory for this device."""
    return db.add_cellar_bottle(bottle.model_dump(), device_id=dev_id)


@router.delete("/api/v1/cellar/{bottle_id}", tags=["cellar"])
def delete_bottle_from_cellar(
    bottle_id: str,
    dev_id: str = Depends(device_id),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Removes a bottle from the device cellar inventory."""
    success = db.delete_cellar_bottle(bottle_id, device_id=dev_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Bottle '{bottle_id}' not found in cellar.")
    return {"status": "deleted", "bottle_id": bottle_id}


# -------------------------------------------------------------
# Privacy / Data Deletion Endpoints (GDPR & App Store compliance)
# -------------------------------------------------------------
@router.delete("/api/v1/me", status_code=204, tags=["privacy"])
def delete_my_data(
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
def search_wines(
    q: str = Query(..., min_length=2, description="Search query string"),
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
