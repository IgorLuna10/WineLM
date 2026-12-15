"""F08 Tonight (Cellar -> Dish) & F09 (Dish -> Wine Styles) Deterministic Scorer (§7).

Scoring weights for cellar bottles:
- Structure fit:     50%
- Drink window:      30% (peak 1.0, ready 0.8 + near-end bonus, unknown 0.5, young 0.2, past 0.1)
- Surplus quantity:  10%
- Private rating:    10%
Zero LLM calls, 100% deterministic and traceable.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DISHES_PATH = Path(__file__).resolve().parent.parent / "knowledge_base" / "dishes.json"

DEFAULT_STRUCTURE_BY_TYPE: Dict[str, Dict[str, int]] = {
    "red": {"acidity": 3, "tannin": 4, "body": 4, "sweetness": 1},
    "white": {"acidity": 4, "tannin": 1, "body": 2, "sweetness": 1},
    "rose": {"acidity": 4, "tannin": 1, "body": 2, "sweetness": 1},
    "sparkling": {"acidity": 5, "tannin": 1, "body": 2, "sweetness": 1},
    "sweet": {"acidity": 4, "tannin": 1, "body": 4, "sweetness": 5},
    "dessert": {"acidity": 4, "tannin": 1, "body": 4, "sweetness": 5},
    "fortified": {"acidity": 3, "tannin": 3, "body": 5, "sweetness": 4},
}


@lru_cache(maxsize=1)
def load_dishes() -> Dict[str, Dict[str, Any]]:
    data = json.loads(DISHES_PATH.read_text(encoding="utf-8"))
    return {d["tag"]: d for d in data.get("dishes", [])}


def list_dish_tags() -> List[Dict[str, Any]]:
    return [
        {"tag": d["tag"], "labels": d["labels"]}
        for d in load_dishes().values()
    ]


def _bottle_structure(bottle: Dict[str, Any]) -> Dict[str, int]:
    profile = bottle.get("profile_json")
    if isinstance(profile, dict):
        struct = profile.get("structure")
        if isinstance(struct, dict) and "acidity" in struct:
            return {
                "acidity": int(struct.get("acidity") or 3),
                "tannin": int(struct.get("tannin") or 1),
                "body": int(struct.get("body") or 3),
                "sweetness": int(struct.get("sweetness") or 1),
            }
    wtype = (bottle.get("wine_type") or "red").lower().strip()
    return dict(DEFAULT_STRUCTURE_BY_TYPE.get(wtype, DEFAULT_STRUCTURE_BY_TYPE["red"]))


def _range_distance_score(val: int, lo: int, hi: int) -> float:
    if lo <= val <= hi:
        return 1.0
    dist = min(abs(val - lo), abs(val - hi))
    return max(0.0, 1.0 - 0.35 * dist)


def _drink_window_score(bottle: Dict[str, Any], now_year: int) -> Tuple[float, Optional[str]]:
    ds = (bottle.get("drink_status") or "unknown").lower()
    to_year = bottle.get("drink_to_year")
    if ds == "peak":
        bonus = 0.0
        reason = "Currently at its peak drink window."
        if to_year and to_year - now_year <= 2:
            reason = f"At peak and approaching the end of its window ({to_year})."
        return min(1.0, 1.0 + bonus), reason
    if ds == "ready":
        score = 0.8
        reason = "Ready to drink now."
        if to_year and to_year - now_year <= 2:
            score = 0.95
            reason = f"Ready now — best enjoyed before {to_year}."
        return score, reason
    if ds == "young":
        return 0.2, "Still young — decanting recommended if opened tonight."
    if ds == "past":
        return 0.1, "Past its typical peak window — check soon."
    return 0.5, None


def score_bottle_for_dishes(
    bottle: Dict[str, Any],
    dishes: List[Dict[str, Any]],
    *,
    now_year: Optional[int] = None,
) -> Tuple[float, List[str]]:
    """Returns (weighted_score_0_to_1, deterministic_why_bullets)."""
    year = now_year or datetime.now(timezone.utc).year
    struct = _bottle_structure(bottle)
    wtype = (bottle.get("wine_type") or "").lower().strip()

    # 1. Structure + color fit (50%)
    fit_scores: List[float] = []
    dish_whys: List[str] = []
    for dish in dishes:
        target = dish["target_structure"]
        dim_scores = [
            _range_distance_score(struct[dim], int(lo), int(hi))
            for dim, (lo, hi) in target.items()
        ]
        struct_avg = sum(dim_scores) / len(dim_scores)

        pref = dish.get("preferred_types") or []
        avoid = dish.get("avoid_types") or []
        if wtype in avoid:
            color_mult = 0.25
        elif wtype in pref:
            color_mult = 1.0
        else:
            color_mult = 0.7

        combined = struct_avg * color_mult
        fit_scores.append(combined)
        if combined >= 0.72:
            dish_whys.append(dish["why_template"])

    structure_fit = sum(fit_scores) / len(fit_scores) if fit_scores else 0.5

    # 2. Drink window readiness (30%)
    dw_score, dw_reason = _drink_window_score(bottle, year)

    # 3. Surplus quantity (10%)
    qty = max(1, int(bottle.get("bottle_count") or 1))
    qty_score = min(1.0, qty / 3.0)

    # 4. Private rating (10%)
    rating = bottle.get("rating")
    rating_score = min(1.0, max(0.0, float(rating) / 5.0)) if rating is not None else 0.5

    total = round(
        0.50 * structure_fit
        + 0.30 * dw_score
        + 0.10 * qty_score
        + 0.10 * rating_score,
        4,
    )

    whys: List[str] = []
    for w in dish_whys:
        if w not in whys:
            whys.append(w)
    if not whys:
        whys.append(f"Closest available structural match from your cellar ({wtype or 'wine'}).")
    if dw_reason:
        whys.append(dw_reason)
    if qty >= 2:
        whys.append(f"You have {qty} bottles in your cellar.")

    return total, whys[:3]


def recommend_for_tonight(
    dish_tags: List[str],
    bottles: List[Dict[str, Any]],
    *,
    source: str = "cellar",
    free_teaser_only: bool = False,
) -> Dict[str, Any]:
    """Computes top-3 deterministic cellar recommendations or style cards."""
    catalog = load_dishes()
    valid_dishes = [catalog[t] for t in dish_tags if t in catalog]
    if not valid_dishes:
        return {"mode": "styles", "bottles": [], "styles": []}

    active_bottles = [
        b for b in bottles
        if (b.get("status") or "in_cellar") == "in_cellar" and int(b.get("bottle_count") or 0) > 0
    ]

    if source == "cellar" and active_bottles:
        scored: List[Tuple[float, List[str], Dict[str, Any]]] = []
        for b in active_bottles:
            sc, whys = score_bottle_for_dishes(b, valid_dishes)
            scored.append((sc, whys, b))
        scored.sort(key=lambda item: item[0], reverse=True)
        top = scored[:3]

        out_bottles: List[Dict[str, Any]] = []
        for rank, (sc, whys, b) in enumerate(top, start=1):
            locked = free_teaser_only and rank > 1
            if locked:
                out_bottles.append(
                    {
                        "rank": rank,
                        "locked": True,
                        "score": round(sc, 2),
                        "bottle_id": b["id"],
                        "headline": "Unlock with WineLM Plus",
                        "vintage": b.get("vintage"),
                        "wine_type": b.get("wine_type"),
                        "drink_status": b.get("drink_status") or "unknown",
                        "why": ["Upgrade to WineLM Plus to see all top matches from your cellar."],
                    }
                )
            else:
                prod = b.get("canonical_producer") or ""
                name = b.get("canonical_wine_name") or ""
                headline = f"{prod} {name}".strip() if prod and prod != name else (name or prod)
                out_bottles.append(
                    {
                        "rank": rank,
                        "locked": False,
                        "score": round(sc, 2),
                        "bottle_id": b["id"],
                        "headline": headline,
                        "vintage": b.get("vintage"),
                        "appellation": b.get("appellation"),
                        "wine_type": b.get("wine_type"),
                        "bottle_count": int(b.get("bottle_count") or 1),
                        "drink_window": b.get("drink_window"),
                        "drink_status": b.get("drink_status") or "unknown",
                        "why": whys,
                    }
                )
        return {"mode": "cellar", "bottles": out_bottles, "styles": []}

    # Fallback / source == "any" -> F09 deterministic wine styles (never specific brands)
    seen_labels = set()
    styles: List[Dict[str, Any]] = []
    for dish in valid_dishes:
        for st in dish.get("fallback_styles") or []:
            if st["label"] not in seen_labels:
                seen_labels.add(st["label"])
                styles.append(st)
    return {"mode": "styles", "bottles": [], "styles": styles[:3]}
