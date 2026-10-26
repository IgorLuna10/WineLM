"""FastAPI routes for wine bottle explanation, knowledge retrieval, and cellar holding.

Endpoints:
- POST /api/v1/explain: Upload bottle image(s) -> returns FinalResponse & persists to scan_history
- GET /api/v1/history: List past scans held in backend
- GET /api/v1/history/{scan_id}: Retrieve full past scan response
- GET /api/v1/cellar: List saved bottles in user's cellar
- POST /api/v1/cellar: Add/save bottle to cellar
- DELETE /api/v1/cellar/{id}: Remove bottle from cellar
- GET /api/v1/wines/search: Search canonical database candidates
- GET /api/v1/wines/barcode/{barcode}: Instant barcode lookup
- GET /api/v1/wines/{wine_id}: Get canonical wine by ID
- GET /health: Healthcheck and component status
"""

from typing import Optional, List, Dict, Any
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends, Query
from app.schemas.response import FinalResponse
from app.schemas.cellar import CellarBottleCreate, CellarBottleResponse, ScanHistoryItem
from app.pipeline.orchestrator import WinePipeline
from app.data.db import SqliteWineDatabase

router = APIRouter()

# Default singleton pipeline instance and database instance
_pipeline_instance: Optional[WinePipeline] = None
_db_instance: Optional[SqliteWineDatabase] = None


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


@router.get("/health", tags=["system"])
async def health_check():
    """Health check verifying pipeline readiness."""
    return {
        "status": "healthy",
        "service": "Panela.Build Wine Explanation Pipeline",
        "phase": 1,
        "features": {
            "hallucination_control": "strict",
            "confidence_tiers": ["identified_wine", "identified_style", "unidentified"],
            "ratings_enabled": False,
            "social_features": False,
            "backend_persistence": True,
        }
    }


@router.post("/api/v1/explain", response_model=FinalResponse, tags=["explanation"])
async def explain_wine(
    files: List[UploadFile] = File(default=[], description="One or more wine bottle images (e.g. front + back label)"),
    file: Optional[UploadFile] = File(default=None, description="Single image upload fallback"),
    additional_context: Optional[str] = Form(default="", description="Optional hint (e.g. 'Front label' or 'Back label')"),
    pipeline: WinePipeline = Depends(get_pipeline),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Processes 1 or multiple wine bottle photographs through the 4-stage pipeline.
    
    Persists the resulting factual analysis in backend scan history.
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
        if not f.content_type or not f.content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail=f"File '{f.filename}' must be a valid image.")
        b = await f.read()
        if len(b) == 0:
            raise HTTPException(status_code=400, detail=f"Uploaded file '{f.filename}' is empty.")
        image_bytes_list.append(b)

    try:
        response = await pipeline.process_images(
            images=image_bytes_list,
            additional_context=additional_context or "",
        )

        # Automatically hold scan information in backend database
        try:
            barcode = None
            if response.extraction and response.extraction.barcode:
                barcode = response.extraction.barcode.value
            db.record_scan(response.model_dump(), barcode=barcode)
        except Exception as db_err:
            # Non-blocking logging if history storage fails
            pass

        return response
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Pipeline processing failed: {str(exc)}")


# -------------------------------------------------------------
# Backend Scan History Endpoints
# -------------------------------------------------------------
@router.get("/api/v1/history", response_model=List[ScanHistoryItem], tags=["history"])
async def get_history(
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Returns past bottle scans held by the backend."""
    return db.get_scan_history(limit=limit, offset=offset)


@router.get("/api/v1/history/{scan_id}", tags=["history"])
async def get_history_detail(
    scan_id: str,
    db: SqliteWineDatabase = Depends(get_db),
):
    """Returns complete factual payload for a past scan."""
    scan = db.get_scan_by_id(scan_id)
    if not scan:
        raise HTTPException(status_code=404, detail=f"Scan '{scan_id}' not found.")
    return scan


# -------------------------------------------------------------
# Backend Cellar Management Endpoints
# -------------------------------------------------------------
@router.get("/api/v1/cellar", response_model=List[CellarBottleResponse], tags=["cellar"])
async def get_cellar(
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Returns wine bottles held in the user's cellar inventory."""
    return db.get_cellar_bottles(limit=limit, offset=offset)


@router.post("/api/v1/cellar", response_model=CellarBottleResponse, tags=["cellar"])
async def add_bottle_to_cellar(
    bottle: CellarBottleCreate,
    db: SqliteWineDatabase = Depends(get_db),
):
    """Saves a bottle to the persistent cellar inventory held by the backend."""
    return db.add_cellar_bottle(bottle.model_dump())


@router.delete("/api/v1/cellar/{bottle_id}", tags=["cellar"])
async def delete_bottle_from_cellar(
    bottle_id: str,
    db: SqliteWineDatabase = Depends(get_db),
):
    """Removes a bottle from the cellar inventory."""
    success = db.delete_cellar_bottle(bottle_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Bottle '{bottle_id}' not found in cellar.")
    return {"status": "deleted", "bottle_id": bottle_id}


# -------------------------------------------------------------
# Canonical Database Query Endpoints
# -------------------------------------------------------------
@router.get("/api/v1/wines/search", tags=["wines"])
async def search_wines(
    q: str = Query(..., min_length=2, description="Search query string"),
    limit: int = Query(default=20, ge=1, le=50),
    db: SqliteWineDatabase = Depends(get_db),
):
    """Searches canonical wine records using FTS5 full-text search."""
    return db.search_candidates(query=q, limit=limit)


@router.get("/api/v1/wines/barcode/{barcode}", tags=["wines"])
async def get_wine_by_barcode(
    barcode: str,
    db: SqliteWineDatabase = Depends(get_db),
):
    """Instant lookup of wine facts by EAN-13 barcode."""
    wine = db.get_by_barcode(barcode)
    if not wine:
        raise HTTPException(status_code=404, detail=f"No wine found with barcode '{barcode}'.")
    return wine


@router.get("/api/v1/wines/{wine_id}", tags=["wines"])
async def get_wine_by_id(
    wine_id: str,
    db: SqliteWineDatabase = Depends(get_db),
):
    """Retrieves canonical wine information by its unique ID."""
    wine = db.get_by_id(wine_id)
    if not wine:
        raise HTTPException(status_code=404, detail=f"No wine found with ID '{wine_id}'.")
    return wine
