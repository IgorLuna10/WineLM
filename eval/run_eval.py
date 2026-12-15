#!/usr/bin/env python3
"""Golden-Set Evaluation Harness (F24).

Measures WineLM's end-to-end extraction & identification quality across labeled
bottle photos:
- Per-field accuracy: producer, vintage, appellation, grapes, wine_type
- Unidentified rate
- Escalation rate (when GEMINI_MODEL_CASCADE is enabled)
- Latency (avg / p95 ms) and measured USD cost

Private labeled photos live in `eval/cases.jsonl` (gitignored).
A runnable public fixture sample lives in `eval/cases.sample.jsonl`.

Usage:
    # Offline mock smoke baseline
    python eval/run_eval.py --cases eval/cases.sample.jsonl --out eval/baseline.mock.json

    # Live Gemini eval against your private golden set
    GEMINI_API_KEY=... python eval/run_eval.py --live --cases eval/cases.jsonl --out eval/baseline.live.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.models.gemini import GeminiFlashVLM
from app.pipeline.extraction import ExtractionStage, MockVLMBackend
from app.pipeline.orchestrator import WinePipeline


def _norm(val: Any) -> str:
    if not val:
        return ""
    if hasattr(val, "value"):
        val = val.value
    s = unicodedata.normalize("NFKD", str(val))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return " ".join(s.lower().strip().split())


def _field_match_str(expected: Optional[str], actual: Optional[str]) -> bool:
    ne, na = _norm(expected), _norm(actual)
    if not ne:
        return True
    if not na:
        return False
    return ne == na or ne in na or na in ne


def _grapes_match(expected: List[str], actual: List[str]) -> bool:
    if not expected:
        return True
    exp_set = {_norm(g) for g in expected if g}
    act_set = {_norm(g) for g in actual if g}
    return bool(exp_set and exp_set.issubset(act_set))


def load_cases(cases_path: Path) -> List[Dict[str, Any]]:
    cases: List[Dict[str, Any]] = []
    with cases_path.open("r", encoding="utf-8") as f:
        for line_no, raw in enumerate(f, start=1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            obj = json.loads(line)
            if "id" not in obj or "images" not in obj or "expected" not in obj:
                raise ValueError(f"Invalid case on line {line_no}: requires id, images, expected")
            cases.append(obj)
    return cases


def score_case(case: Dict[str, Any], response_dict: Dict[str, Any]) -> Dict[str, Any]:
    expected = case.get("expected") or {}
    summary = response_dict.get("summary") or {}
    extraction = response_dict.get("extraction") or {}
    metrics = response_dict.get("metrics") or {}

    actual_producer = (
        (summary.get("match_info") or {}).get("canonical_producer")
        or (extraction.get("producer") or {}).get("value")
    )
    actual_appellation = summary.get("appellation") or (extraction.get("appellation") or {}).get("value")
    actual_vintage = summary.get("vintage") or (extraction.get("vintage") or {}).get("value")
    actual_wine_type = summary.get("wine_type") or (extraction.get("wine_type") or {}).get("value")
    actual_grapes = summary.get("grapes") or [
        g.get("value") for g in (extraction.get("grape_varieties") or []) if g.get("value")
    ]

    checks: Dict[str, Optional[bool]] = {}
    if expected.get("producer") is not None:
        checks["producer"] = _field_match_str(expected["producer"], actual_producer)
    if expected.get("vintage") is not None:
        checks["vintage"] = actual_vintage == expected["vintage"]
    if expected.get("appellation") is not None:
        checks["appellation"] = _field_match_str(expected["appellation"], actual_appellation)
    if expected.get("wine_type") is not None:
        checks["wine_type"] = _norm(expected["wine_type"]) == _norm(actual_wine_type)
    if expected.get("grapes"):
        checks["grapes"] = _grapes_match(expected["grapes"], actual_grapes)

    tier = summary.get("tier") or "unidentified"
    uncertainties = response_dict.get("uncertainties") or []
    validator_flags = [u for u in uncertainties if "http://" in u or "https://" in u or "validation error" in u.lower()]

    return {
        "id": case["id"],
        "tier": tier,
        "unidentified": tier == "unidentified",
        "checks": checks,
        "validator_flags": validator_flags,
        "model_used": metrics.get("model_used"),
        "escalated": bool(metrics.get("escalated", False)),
        "latency_ms": float(metrics.get("total_pipeline_ms") or 0.0),
        "cost_usd": float(metrics.get("estimated_cost_usd") or 0.0),
    }


def summarize_results(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    fields = ["producer", "vintage", "appellation", "grapes", "wine_type"]
    field_accuracy: Dict[str, Optional[float]] = {}
    for field in fields:
        vals = [r["checks"][field] for r in results if field in r["checks"] and r["checks"][field] is not None]
        field_accuracy[field] = round(sum(1 for v in vals if v) / len(vals), 4) if vals else None

    total = len(results)
    latencies = sorted(r["latency_ms"] for r in results)
    p95_idx = max(0, int(0.95 * (total - 1))) if total else 0
    total_cost = round(sum(r["cost_usd"] for r in results), 6)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_cases": total,
        "field_accuracy": field_accuracy,
        "unidentified_rate": round(sum(1 for r in results if r["unidentified"]) / total, 4) if total else 0.0,
        "escalation_rate": round(sum(1 for r in results if r["escalated"]) / total, 4) if total else 0.0,
        "validator_flag_count": sum(len(r["validator_flags"]) for r in results),
        "avg_latency_ms": round(sum(latencies) / total, 1) if total else 0.0,
        "p95_latency_ms": round(latencies[p95_idx], 1) if total else 0.0,
        "total_cost_usd": total_cost,
        "avg_cost_usd": round(total_cost / total, 6) if total else 0.0,
        "cases": results,
    }


async def run_eval(cases_path: Path, live: bool = False) -> Dict[str, Any]:
    cases = load_cases(cases_path)
    backend = GeminiFlashVLM() if live else MockVLMBackend()
    pipeline = WinePipeline(extraction_stage=ExtractionStage(backend=backend))

    results: List[Dict[str, Any]] = []
    for case in cases:
        img_bytes = []
        for rel in case["images"]:
            p = Path(rel)
            if not p.is_absolute():
                p = ROOT / p
            img_bytes.append(p.read_bytes())

        response = await pipeline.process_images(img_bytes)
        results.append(score_case(case, response.model_dump(mode="json")))

    return summarize_results(results)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run WineLM F24 golden-set evaluation harness")
    default_cases = ROOT / "eval" / ("cases.jsonl" if (ROOT / "eval" / "cases.jsonl").exists() else "cases.sample.jsonl")
    parser.add_argument("--cases", type=Path, default=default_cases, help="Path to JSONL eval cases")
    parser.add_argument("--live", action="store_true", help="Call live Gemini backend (requires GEMINI_API_KEY)")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON report output path")
    args = parser.parse_args()

    report = asyncio.run(run_eval(args.cases, live=args.live))
    print(json.dumps({k: v for k, v in report.items() if k != "cases"}, indent=2))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"[✓] Wrote eval report to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
