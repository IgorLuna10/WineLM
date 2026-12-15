"""Deterministic Drink Window & Status Helper (WineLM v2 §6).

Computes absolute drink-from / drink-to / peak years from a bottle's vintage
and serving-profile offsets, and derives a pure drink_status label:
- 'unknown'  (NV wines or missing window — never invent a window)
- 'young'    (current_year < drink_from_year)
- 'peak'     (within peak window or middle sweet spot)
- 'ready'    (within [drink_from_year, drink_to_year])
- 'past'     (current_year > drink_to_year)
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Optional, Dict, Any


def compute_drink_window(
    vintage: Optional[int],
    offsets: Optional[Dict[str, int]],
    current_year: Optional[int] = None,
) -> Dict[str, Any]:
    """Computes absolute window years and status from vintage + serving offsets."""
    if not vintage or not offsets:
        return {
            "status": "unknown",
            "drink_from_year": None,
            "drink_to_year": None,
            "peak_year": None,
        }

    min_off = offsets.get("min")
    max_off = offsets.get("max")
    if min_off is None or max_off is None:
        return {
            "status": "unknown",
            "drink_from_year": None,
            "drink_to_year": None,
            "peak_year": None,
        }

    drink_from = int(vintage) + int(min_off)
    drink_to = int(vintage) + int(max_off)
    peak_off = offsets.get("peak")
    peak_year = int(vintage) + int(peak_off) if peak_off is not None else None

    status = derive_drink_status(drink_from, drink_to, peak_year, current_year=current_year)
    return {
        "status": status,
        "drink_from_year": drink_from,
        "drink_to_year": drink_to,
        "peak_year": peak_year,
    }


def derive_drink_status(
    drink_from_year: Optional[int],
    drink_to_year: Optional[int],
    peak_year: Optional[int] = None,
    current_year: Optional[int] = None,
) -> str:
    """Pure helper deriving drink status from absolute window years."""
    if drink_from_year is None or drink_to_year is None:
        return "unknown"

    year = current_year if current_year is not None else datetime.now(timezone.utc).year
    if year < drink_from_year:
        return "young"
    if year > drink_to_year:
        return "past"
    if peak_year is not None and abs(year - peak_year) <= 1:
        return "peak"
    return "ready"
