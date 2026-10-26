"""Schemas for Cellar Inventory and Scan History holding in Backend."""

from __future__ import annotations
from typing import Optional, List
from pydantic import BaseModel, Field


class CellarBottleCreate(BaseModel):
    wine_id: Optional[str] = None
    canonical_producer: str
    canonical_wine_name: str
    cuvee: Optional[str] = None
    vintage: Optional[int] = None
    appellation: Optional[str] = None
    wine_type: Optional[str] = None
    bottle_count: int = Field(default=1, ge=1)
    storage_location: Optional[str] = None
    user_notes: Optional[str] = None
    drink_window: Optional[str] = None


class CellarBottleResponse(CellarBottleCreate):
    id: str
    created_at: Optional[str] = None


class ScanHistoryItem(BaseModel):
    id: str
    created_at: str
    barcode: Optional[str] = None
    canonical_producer: Optional[str] = None
    canonical_wine_name: Optional[str] = None
    vintage: Optional[int] = None
    tier: Optional[str] = None
    headline: Optional[str] = None
