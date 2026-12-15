"""Schemas for Cellar 2.0 Inventory, Private Tasting Journal, and Scan History."""

from __future__ import annotations
from typing import Optional, List, Dict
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
    drink_from_year: Optional[int] = Field(default=None, ge=1900, le=2150)
    drink_to_year: Optional[int] = Field(default=None, ge=1900, le=2150)
    peak_year: Optional[int] = Field(default=None, ge=1900, le=2150)
    status: str = Field(default="in_cellar", pattern="^(in_cellar|consumed|wishlist)$")
    tags: List[str] = Field(default_factory=list, max_length=15)
    profile_json: Optional[Dict[str, object]] = None
    purchase_price: Optional[float] = Field(default=None, ge=0, le=1000000)
    purchase_currency: Optional[str] = Field(default=None, max_length=8)
    purchase_date: Optional[str] = Field(default=None, max_length=32)
    purchase_place: Optional[str] = Field(default=None, max_length=200)
    rating: Optional[float] = Field(default=None, ge=0.5, le=5.0)
    remind: bool = False
    photo_thumb_key: Optional[str] = Field(default=None, max_length=300)
    photo_front_key: Optional[str] = Field(default=None, max_length=300)
    photo_back_key: Optional[str] = Field(default=None, max_length=300)


class CellarBottleUpdate(BaseModel):
    bottle_count: Optional[int] = Field(default=None, ge=0, le=999)
    storage_location: Optional[str] = Field(default=None, max_length=200)
    user_notes: Optional[str] = Field(default=None, max_length=1000)
    drink_window: Optional[str] = Field(default=None, max_length=100)
    drink_from_year: Optional[int] = Field(default=None, ge=1900, le=2150)
    drink_to_year: Optional[int] = Field(default=None, ge=1900, le=2150)
    peak_year: Optional[int] = Field(default=None, ge=1900, le=2150)
    status: Optional[str] = Field(default=None, pattern="^(in_cellar|consumed|wishlist)$")
    tags: Optional[List[str]] = Field(default=None, max_length=15)
    purchase_price: Optional[float] = Field(default=None, ge=0, le=1000000)
    purchase_currency: Optional[str] = Field(default=None, max_length=8)
    purchase_date: Optional[str] = Field(default=None, max_length=32)
    purchase_place: Optional[str] = Field(default=None, max_length=200)
    rating: Optional[float] = Field(default=None, ge=0.5, le=5.0)
    remind: Optional[bool] = None
    photo_thumb_key: Optional[str] = Field(default=None, max_length=300)
    photo_front_key: Optional[str] = Field(default=None, max_length=300)
    photo_back_key: Optional[str] = Field(default=None, max_length=300)


class CellarBottleResponse(BaseModel):
    id: str
    wine_id: Optional[str] = None
    canonical_producer: str
    canonical_wine_name: str
    cuvee: Optional[str] = None
    vintage: Optional[int] = None
    appellation: Optional[str] = None
    wine_type: Optional[str] = None
    bottle_count: int = 1
    storage_location: Optional[str] = None
    user_notes: Optional[str] = None
    drink_window: Optional[str] = None
    drink_from_year: Optional[int] = None
    drink_to_year: Optional[int] = None
    peak_year: Optional[int] = None
    status: str = "in_cellar"
    tags: List[str] = Field(default_factory=list)
    drink_status: str = "unknown"
    rev: int = 1
    profile_json: Optional[Dict[str, object]] = None
    purchase_price: Optional[float] = None
    purchase_currency: Optional[str] = None
    purchase_date: Optional[str] = None
    purchase_place: Optional[str] = None
    rating: Optional[float] = None
    remind: bool = False
    photo_thumb_key: Optional[str] = None
    photo_front_key: Optional[str] = None
    photo_back_key: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class ConsumeBottleRequest(BaseModel):
    quantity: int = Field(default=1, ge=1, le=99)
    note: Optional[str] = Field(default=None, max_length=1000)
    occasion: Optional[str] = Field(default=None, max_length=120)
    rating_private: Optional[int] = Field(default=None, ge=1, le=5)


class JournalEntryResponse(BaseModel):
    id: str
    bottle_id: Optional[str] = None
    wine_headline: str
    vintage: Optional[int] = None
    occasion: Optional[str] = None
    rating_private: Optional[int] = None
    note: Optional[str] = None
    consumed_at: str
    created_at: Optional[str] = None


class ConsumeBottleResponse(BaseModel):
    bottle: CellarBottleResponse
    journal_entry: Optional[JournalEntryResponse] = None


class CellarStatsResponse(BaseModel):
    total_entries: int
    total_bottles: int
    by_type: Dict[str, int] = Field(default_factory=dict)
    by_drink_status: Dict[str, int] = Field(default_factory=dict)
    consumed_count: int = 0
    wishlist_count: int = 0


class ScanHistoryItem(BaseModel):
    id: str
    created_at: str
    barcode: Optional[str] = None
    canonical_producer: Optional[str] = None
    canonical_wine_name: Optional[str] = None
    vintage: Optional[int] = None
    tier: Optional[str] = None
    headline: Optional[str] = None
    locked: bool = False
