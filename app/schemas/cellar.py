"""Schemas for Cellar Inventory and Scan History holding in Backend."""

from __future__ import annotations
from typing import Optional, List
from pydantic import BaseModel, Field


class CellarBottleCreate(BaseModel):
    wine_id: Optional[str] = Field(default=None, max_length=100)
    canonical_producer: str = Field(..., min_length=1, max_length=200)
    canonical_wine_name: str = Field(..., min_length=1, max_length=200)
    cuvee: Optional[str] = Field(default=None, max_length=200)
    vintage: Optional[int] = Field(default=None, ge=1850, le=2100)
    appellation: Optional[str] = Field(default=None, max_length=200)
    wine_type: Optional[str] = Field(default=None, max_length=50)
    bottle_count: int = Field(default=1, ge=1, le=999)
    storage_location: Optional[str] = Field(default=None, max_length=200)
    user_notes: Optional[str] = Field(default=None, max_length=1000)
    drink_window: Optional[str] = Field(default=None, max_length=100)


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
