"""Phase 0 Foundations Tests:
- PostgresUserStore pooler safety (prepare_threshold=None) & schema integrity
- Per-scan cost calculation & scan_events audit logging
- F23 Model Cascade behind GEMINI_MODEL_CASCADE feature flag (OFF by default)
- F24 Golden-Set Eval Harness scoring & offline execution
"""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import List, Optional

import pytest

from app.data.db import SqliteWineDatabase
from app.models.gemini import compute_gemini_cost_usd
from app.pipeline.extraction import (
    ExtractionStage,
    parse_cascade_models,
    should_escalate_extraction,
)
from app.schemas.extraction import ConfidenceField, ExtractionOutput, LabelQuality, WineType


def test_compute_gemini_cost_usd_pricing():
    # Mock or zero tokens with mock model -> $0
    assert compute_gemini_cost_usd("mock", 0, 0) == 0.0
    # Flash-lite pricing: $0.10 / 1M input + $0.40 / 1M output
    lite_cost = compute_gemini_cost_usd("gemini-3.1-flash-lite", 1000, 500)
    assert lite_cost == pytest.approx(0.0003, rel=1e-3)
    # Flash pricing: $0.30 / 1M input + $2.50 / 1M output
    flash_cost = compute_gemini_cost_usd("gemini-3.5-flash", 1000, 500)
    assert flash_cost == pytest.approx(0.00155, rel=1e-3)
    assert flash_cost > lite_cost


def test_scan_events_persistence_and_summary(tmp_path: Path):
    db = SqliteWineDatabase(user_db_path=tmp_path / "user.sqlite")
    principal = f"d:{uuid.uuid4()}"

    evt_id = db.record_scan_event(
        principal,
        model="gemini-3.5-flash",
        photos=2,
        prompt_tokens=1400,
        output_tokens=420,
        latency_ms=2850.5,
        cost_usd=0.00147,
        tier="identified_wine",
        escalated=False,
    )
    assert evt_id.startswith("evt_")

    db.record_scan_event(
        principal,
        model="gemini-3.5-flash",
        photos=1,
        prompt_tokens=1100,
        output_tokens=300,
        latency_ms=3100.0,
        cost_usd=0.00108,
        tier="unidentified",
        escalated=True,
    )

    summary = db.get_scan_events_summary(days=7)
    assert len(summary) == 1
    row = summary[0]
    assert row["model"] == "gemini-3.5-flash"
    assert row["scans"] == 2
    assert row["unidentified_scans"] == 1
    assert row["escalated_scans"] == 1
    assert row["total_prompt_tokens"] == 2500
    assert row["total_output_tokens"] == 720
    assert float(row["total_cost_usd"]) == pytest.approx(0.00255, rel=1e-3)


def test_postgres_connect_disables_prepared_statements():
    from app.data.postgres_store import PostgresUserStore

    captured_kwargs = {}

    class DummyPsycopg:
        def connect(self, dsn, **kwargs):
            captured_kwargs.update(kwargs)
            return SimpleNamespace()

    store = PostgresUserStore.__new__(PostgresUserStore)
    store._psycopg = DummyPsycopg()
    store._dict_row = object()
    store.dsn = "postgresql://example"
    store._connect()

    assert captured_kwargs.get("prepare_threshold") is None


def test_postgres_schema_and_alembic_migration_define_rls_and_scan_events():
    root = Path(__file__).resolve().parent.parent
    schema_sql = (root / "app" / "data" / "postgres_schema.sql").read_text(encoding="utf-8")
    mig_py = (root / "migrations" / "versions" / "0001_phase0_foundations.py").read_text(encoding="utf-8")

    for text in (schema_sql, mig_py):
        assert "CREATE TABLE IF NOT EXISTS scan_events" in text
        assert "ALTER TABLE scan_events ENABLE ROW LEVEL SECURITY" in text
        assert "ALTER TABLE cellar_bottles ENABLE ROW LEVEL SECURITY" in text
        assert "ALTER TABLE scan_history ENABLE ROW LEVEL SECURITY" in text


def test_cascade_off_by_default(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL_CASCADE", raising=False)
    assert parse_cascade_models() == []
    assert parse_cascade_models("gemini-3.1-flash-lite, gemini-3.5-flash") == [
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash",
    ]


def test_should_escalate_rules():
    good = ExtractionOutput(
        producer=ConfidenceField(value="Château Margaux", confidence=0.95),
        wine_name=ConfidenceField(value="Grand Vin", confidence=0.90),
        appellation=ConfidenceField(value="Margaux", confidence=0.92),
        vintage=ConfidenceField(value=2019, confidence=0.98),
        label_quality=LabelQuality.HIGH,
    )
    assert should_escalate_extraction(good, ok=True, salvaged=False, min_conf=0.65) is False
    # Truncated JSON salvage triggers escalation
    assert should_escalate_extraction(good, ok=True, salvaged=True, min_conf=0.65) is True

    # Low mean confidence triggers escalation
    weak = ExtractionOutput(
        producer=ConfidenceField(value="Unclear Estate", confidence=0.52),
        appellation=ConfidenceField(value="Unknown AOC", confidence=0.48),
        label_quality=LabelQuality.LOW,
    )
    assert should_escalate_extraction(weak, ok=True, salvaged=False, min_conf=0.65) is True

    # Missing both producer and appellation triggers escalation even if vintage is confident
    no_identity = ExtractionOutput(
        vintage=ConfidenceField(value=2022, confidence=0.99),
        label_quality=LabelQuality.MEDIUM,
    )
    assert should_escalate_extraction(no_identity, ok=True, salvaged=False, min_conf=0.65) is True


class _CascadeTestBackend:
    """Fake backend supporting model_override & token metadata for cascade tests."""

    def __init__(self, responses_by_model: dict[str, tuple[str, int, int, float]]):
        self.responses = responses_by_model
        self.calls: List[Optional[str]] = []
        self.last_call_meta: dict[str, object] = {}

    async def extract_label(
        self,
        image_bytes: bytes,
        prompt: str,
        system_prompt: str,
        model_override: Optional[str] = None,
    ) -> str:
        return await self.extract_labels([image_bytes], prompt, system_prompt, model_override=model_override)

    async def extract_labels(
        self,
        images: List[bytes],
        prompt: str,
        system_prompt: str,
        model_override: Optional[str] = None,
    ) -> str:
        self.calls.append(model_override)
        key = model_override or "default"
        payload, p_tok, o_tok, cost = self.responses[key]
        self.last_call_meta = {
            "model": key,
            "prompt_tokens": p_tok,
            "output_tokens": o_tok,
            "cost_usd": cost,
        }
        return payload


def test_f23_cascade_does_not_escalate_on_high_confidence():
    strong_json = ExtractionOutput(
        producer=ConfidenceField(value="San Ghjuvà", confidence=0.96),
        wine_name=ConfidenceField(value="Armunia", confidence=0.92),
        appellation=ConfidenceField(value="Île de Beauté", confidence=0.90),
        vintage=ConfidenceField(value=2025, confidence=0.98),
        wine_type=ConfidenceField(value=WineType.WHITE, confidence=0.95),
        label_quality=LabelQuality.HIGH,
    ).model_dump_json()

    backend = _CascadeTestBackend(
        {
            "fast-lite": (strong_json, 900, 280, 0.0002),
            "strong-flash": (strong_json, 900, 300, 0.0010),
        }
    )
    stage = ExtractionStage(backend=backend, cascade_models=["fast-lite", "strong-flash"])
    parsed, _ = asyncio.run(stage.run(b"fake-img"))

    assert backend.calls == ["fast-lite"]
    assert parsed.producer.value == "San Ghjuvà"
    assert stage.last_meta.escalated is False
    assert stage.last_meta.model_used == "fast-lite"
    assert stage.last_meta.prompt_tokens == 900
    assert stage.last_meta.cost_usd == pytest.approx(0.0002, rel=1e-4)


def test_f23_cascade_escalates_on_weak_first_pass_and_sums_cost():
    weak_json = ExtractionOutput(
        producer=ConfidenceField(value=None, confidence=0.0),
        appellation=ConfidenceField(value=None, confidence=0.0),
        vintage=ConfidenceField(value=2025, confidence=0.80),
        label_quality=LabelQuality.LOW,
    ).model_dump_json()
    strong_json = ExtractionOutput(
        producer=ConfidenceField(value="San Ghjuvà", confidence=0.96),
        wine_name=ConfidenceField(value="Armunia", confidence=0.94),
        appellation=ConfidenceField(value="Île de Beauté", confidence=0.92),
        vintage=ConfidenceField(value=2025, confidence=0.99),
        wine_type=ConfidenceField(value=WineType.WHITE, confidence=0.96),
        label_quality=LabelQuality.HIGH,
    ).model_dump_json()

    backend = _CascadeTestBackend(
        {
            "fast-lite": (weak_json, 800, 200, 0.00016),
            "strong-flash": (strong_json, 950, 350, 0.00116),
        }
    )
    stage = ExtractionStage(backend=backend, cascade_models=["fast-lite", "strong-flash"])
    parsed, _ = asyncio.run(stage.run(b"fake-img"))

    assert backend.calls == ["fast-lite", "strong-flash"]
    assert parsed.producer.value == "San Ghjuvà"
    assert stage.last_meta.escalated is True
    assert stage.last_meta.model_used == "strong-flash"
    assert stage.last_meta.prompt_tokens == 1750
    assert stage.last_meta.output_tokens == 550
    assert stage.last_meta.cost_usd == pytest.approx(0.00132, rel=1e-4)


def test_f24_eval_harness_runs_sample_fixture():
    from eval.run_eval import run_eval

    sample_cases = Path(__file__).resolve().parent.parent / "eval" / "cases.sample.jsonl"
    report = asyncio.run(run_eval(sample_cases, live=False))

    assert report["total_cases"] == 1
    assert report["field_accuracy"]["producer"] == 1.0
    assert report["field_accuracy"]["vintage"] == 1.0
    assert report["field_accuracy"]["appellation"] == 1.0
    assert report["field_accuracy"]["wine_type"] == 1.0
    assert report["field_accuracy"]["grapes"] == 1.0
    assert report["unidentified_rate"] == 0.0
    assert report["validator_flag_count"] == 0
