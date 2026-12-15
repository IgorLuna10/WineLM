"""Unit tests for Panela.Build wine pipeline."""

import asyncio
from app.schemas.extraction import ExtractionOutput, ConfidenceField, LabelQuality, WineType
from app.schemas.response import ConfidenceTier, FinalResponse
from app.data.db import SqliteWineDatabase
from app.pipeline.extraction import merge_extractions
from app.pipeline.identification import IdentificationStage
from app.pipeline.knowledge import KnowledgeStage
from app.pipeline.validator import HallucinationValidator
from app.pipeline.generation import GenerationStage
from app.pipeline.orchestrator import WinePipeline
from app.models.gemini import GeminiFlashVLM


def test_end_to_end_pipeline():
    pipeline = WinePipeline()
    dummy_bytes = b"fake_bottle_image_bytes"
    response = asyncio.run(pipeline.process_image(dummy_bytes))

    assert isinstance(response, FinalResponse)
    assert response.summary.tier == ConfidenceTier.IDENTIFIED_WINE
    assert response.summary.headline is not None
    assert response.drinking_guide is not None
    assert response.drinking_guide.temperature.min_c <= response.drinking_guide.temperature.max_c
    assert response.tasting_notes is not None
    assert response.food_pairings is not None
    assert len(response.uncertainties) > 0
    assert len(response.traceability_log) > 0
    assert response.capture_advice is not None


def test_identification_barcode_sqlite():
    id_stage = IdentificationStage()
    extraction = ExtractionOutput(
        barcode=ConfidenceField(value="3256228001010", confidence=0.99),
    )
    match_info, ref_data, _ = id_stage.run(extraction)
    assert match_info is not None
    assert match_info.matched_id == "ref_faiveley_mercurey_2020"
    assert match_info.match_source == "sqlite_ean_barcode_index"
    assert match_info.match_confidence >= 0.95


def test_identification_fuzzy_sqlite():
    id_stage = IdentificationStage()
    extraction = ExtractionOutput(
        producer=ConfidenceField(value="Domaine Faiveley", confidence=0.9),
        wine_name=ConfidenceField(value="Mercurey 1er Cru Myglands", confidence=0.85),
        vintage=ConfidenceField(value=2020, confidence=0.95),
    )
    match_info, ref_data, _ = id_stage.run(extraction)
    assert match_info is not None
    assert match_info.matched_id == "ref_faiveley_mercurey_2020"
    assert match_info.match_source == "sqlite_fts_fuzzy_match"


def test_multi_image_fusion_front_and_back():
    # Front label has clear producer & appellation, but no barcode or ABV
    front_label = ExtractionOutput(
        producer=ConfidenceField(value="Château Lynch-Bages", confidence=0.98),
        appellation=ConfidenceField(value="Pauillac", confidence=0.95),
        vintage=ConfidenceField(value=2018, confidence=0.90),
        barcode=ConfidenceField(value=None, confidence=0.0),
        abv=ConfidenceField(value=None, confidence=0.0),
        label_quality=LabelQuality.HIGH,
    )

    # Back label has barcode and ABV, but producer is tiny/absent
    back_label = ExtractionOutput(
        producer=ConfidenceField(value=None, confidence=0.0),
        appellation=ConfidenceField(value="Pauillac", confidence=0.60),
        barcode=ConfidenceField(value="3348120018012", confidence=0.99),
        abv=ConfidenceField(value=14.5, confidence=0.98),
        back_label_text=ConfidenceField(value="Elevé en fûts de chêne français", confidence=0.95),
        label_quality=LabelQuality.MEDIUM,
    )

    fused = merge_extractions(front_label, back_label)

    # Fused record must contain best of both
    assert fused.producer.value == "Château Lynch-Bages"
    assert fused.producer.confidence == 0.98
    assert fused.barcode.value == "3348120018012"
    assert fused.barcode.confidence == 0.99
    assert fused.abv.value == 14.5
    assert fused.back_label_text.value == "Elevé en fûts de chêne français"
    assert fused.label_quality == LabelQuality.HIGH


def test_capture_advice_requests_back_label_when_vintage_barcode_missing():
    gen_stage = GenerationStage()
    kb_stage = KnowledgeStage()

    # Front label only: known appellation, but missing vintage and barcode
    partial_extraction = ExtractionOutput(
        producer=ConfidenceField(value="Domaine Inconnu", confidence=0.8),
        appellation=ConfidenceField(value="Mercurey", confidence=0.85),
        vintage=ConfidenceField(value=None, confidence=0.0),
        barcode=ConfidenceField(value=None, confidence=0.0),
    )
    knowledge, _ = kb_stage.run(partial_extraction, None, None)
    response, _ = gen_stage.run(partial_extraction, None, knowledge, photo_count=1)

    assert response.capture_advice.needs_second_photo is True
    assert response.capture_advice.suggested_label_type == "back_label"
    assert "back label" in response.capture_advice.user_prompt_message.lower()


def test_capture_advice_satisfied_when_multi_photos_provided():
    gen_stage = GenerationStage()
    kb_stage = KnowledgeStage()

    partial_extraction = ExtractionOutput(
        producer=ConfidenceField(value="Domaine Inconnu", confidence=0.8),
        appellation=ConfidenceField(value="Mercurey", confidence=0.85),
    )
    knowledge, _ = kb_stage.run(partial_extraction, None, None)
    # When 2 photos were already submitted:
    response, _ = gen_stage.run(partial_extraction, None, knowledge, photo_count=2)

    assert response.capture_advice.needs_second_photo is False


def test_tier_unidentified_when_label_unreadable():
    gen_stage = GenerationStage()
    kb_stage = KnowledgeStage()

    unreadable_extraction = ExtractionOutput(
        label_quality=LabelQuality.UNREADABLE,
        uncertainties=["Image too blurry to read."],
    )
    knowledge, _ = kb_stage.run(unreadable_extraction, None, None)
    response, _ = gen_stage.run(unreadable_extraction, None, knowledge)

    assert response.summary.tier == ConfidenceTier.UNIDENTIFIED
    assert response.drinking_guide is None
    assert response.tasting_notes is None
    assert response.capture_advice.needs_second_photo is True
    assert response.capture_advice.suggested_label_type == "clearer_shot"


def test_validator_catches_hallucinated_grapes():
    validator = HallucinationValidator()
    gen_stage = GenerationStage(validator=validator)
    kb_stage = KnowledgeStage()

    extraction = ExtractionOutput(
        appellation=ConfidenceField(value="Chablis", confidence=0.95),
        wine_type=ConfidenceField(value=WineType.WHITE, confidence=0.9),
    )
    knowledge, _ = kb_stage.run(extraction, None, None)
    response, _ = gen_stage.run(extraction, None, knowledge)

    # Inject unauthorized grape
    response.tasting_notes.narrative += " Rich hints of cabernet sauvignon."
    is_valid, violations, _ = validator.validate(response, extraction, knowledge)

    assert not is_valid
    assert any("cabernet sauvignon" in v for v in violations)


def test_gemini_flash_fallback():
    # When no API key is set, falls back to MockVLMBackend cleanly without raising
    client = GeminiFlashVLM(api_key=None)
    result = asyncio.run(client.extract_label(b"fake_image", "prompt", "system"))
    assert "producer" in result


def test_gemini_model_constants_validity():
    """Ensure Gemini models are current and do not contain deprecated/retired IDs."""
    from app.models.gemini import DEFAULT_MODEL, FALLBACK_MODELS

    retired_models = {"gemini-1.5-flash", "gemini-1.5-pro", "gemini-1.5-flash-8b", "gemini-2.0-flash"}
    assert DEFAULT_MODEL not in retired_models, f"DEFAULT_MODEL '{DEFAULT_MODEL}' is retired/deprecated"
    for m in FALLBACK_MODELS:
        assert m not in retired_models, f"FALLBACK_MODEL '{m}' is retired/deprecated"

    assert DEFAULT_MODEL.startswith("gemini-")
    assert len(FALLBACK_MODELS) >= 1


def test_corsican_vermentinu_white_wine_pipeline():
    """Regression test for San Ghjuvà Armunia 2025 (IGP Île de Beauté, 100% Vermentinu white)."""
    kb_stage = KnowledgeStage()
    gen_stage = GenerationStage()

    extraction = ExtractionOutput(
        producer=ConfidenceField(value="San Ghjuvà", confidence=0.95),
        wine_name=ConfidenceField(value="Armunia", confidence=0.95),
        appellation=ConfidenceField(value="IGP Île de Beauté", confidence=0.95),
        country=ConfidenceField(value="France", confidence=0.98),
        vintage=ConfidenceField(value=2025, confidence=0.98),
        abv=ConfidenceField(value=12.0, confidence=0.95),
        volume_ml=ConfidenceField(value=187, confidence=0.95),
        grape_varieties=[ConfidenceField(value="100% Vermentinu", confidence=0.95)],
        wine_type=ConfidenceField(value=None, confidence=0.0),  # Test grape-based white inference too
        label_quality=LabelQuality.HIGH,
    )

    knowledge, _ = kb_stage.run(extraction, None, None)
    response, _ = gen_stage.run(extraction, None, knowledge, photo_count=2)

    assert "San Ghjuvà" in response.summary.headline
    assert "Armunia" in response.summary.headline
    assert "European Style Wine" not in response.summary.headline
    assert response.summary.wine_type == WineType.WHITE
    assert response.summary.appellation == "Île de Beauté"
    assert response.summary.region == "Corsica"
    assert "Vermentino" in response.summary.grapes
    assert response.tasting_notes is not None
    assert response.tasting_notes.structure.tannin is None
    assert response.drinking_guide is not None
    assert response.drinking_guide.temperature.min_c == 8.0
    assert response.drinking_guide.temperature.max_c == 10.0
    assert "Burgundy" not in response.drinking_guide.glass_type
    assert response.food_pairings is not None
    assert len(response.food_pairings.recommended) > 0
    assert all("duck" not in d.dish.lower() for d in response.food_pairings.recommended)


def test_unknown_wine_type_does_not_default_to_red():
    """When wine color and grapes are unknown, never fabricate red tannins or Burgundy pairings."""
    kb_stage = KnowledgeStage()
    gen_stage = GenerationStage()

    extraction = ExtractionOutput(
        producer=ConfidenceField(value="San Ghjuvà", confidence=0.95),
        wine_name=ConfidenceField(value="Armunia", confidence=0.92),
        vintage=ConfidenceField(value=2025, confidence=0.95),
        wine_type=ConfidenceField(value=None, confidence=0.0),
        label_quality=LabelQuality.HIGH,
    )

    knowledge, _ = kb_stage.run(extraction, None, None)
    response, _ = gen_stage.run(extraction, None, knowledge, photo_count=1)

    assert response.summary.headline == "2025 San Ghjuvà Armunia"
    assert response.summary.wine_type is None
    assert response.tasting_notes is not None
    assert response.tasting_notes.structure.tannin is None
    assert "notes of ." not in response.tasting_notes.narrative
    assert response.drinking_guide is not None
    assert response.drinking_guide.glass_type == "Universal wine glass"
    assert response.food_pairings is not None
    assert response.food_pairings.recommended == []


def test_truncated_vlm_json_salvage_and_no_pydantic_leak():
    """Truncated JSON recovers complete fields and never leaks Pydantic error URLs to users."""
    from app.pipeline.extraction import _parse_extraction_output

    truncated = (
        '{\n'
        '  "producer": {"value": "Les Vignerons d\'Aghione", "confidence": 0.9, "source_text": "Les Vignerons"},\n'
        '  "appellation": {"value": "Île de Beauté", "confidence": 0.95, "source_text": "ÎLE DE BEAUTÉ"},\n'
        '  "wine_type": {"value": "Vin Blanc", "confidence": 0.95, "source_text": "VIN BLANC"},\n'
        '  "abv": {"value": "12% vol", "confidence": 0.95, "source_text": "12% vol"},\n'
        '  "back_label_text": {"value": "Embouteillé par EMB 71090D, CS10313, '
    )
    parsed, ok = _parse_extraction_output(truncated)
    assert ok is True
    assert parsed.appellation.value == "Île de Beauté"
    assert parsed.wine_type.value == WineType.WHITE
    assert parsed.abv.value == 12.0

    completely_broken, ok_broken = _parse_extraction_output("not json at all")
    assert ok_broken is False
    assert all("pydantic.dev" not in u for u in completely_broken.uncertainties)
    assert all("validation error" not in u.lower() for u in completely_broken.uncertainties)


def test_structured_drink_window_and_vibe_tags():
    """Verify NV returns unknown, vintage returns structured years/status, and vibe_tag is deterministic."""
    from app.pipeline.drink_window import compute_drink_window, derive_drink_status

    # NV wine never invents a window
    nv = compute_drink_window(None, {"min": 0, "max": 3, "peak": 1}, current_year=2026)
    assert nv["status"] == "unknown"
    assert nv["drink_from_year"] is None

    # Vintage wine computes young / peak / ready / past deterministically
    assert derive_drink_status(2028, 2035, 2031, current_year=2026) == "young"
    assert derive_drink_status(2025, 2028, 2026, current_year=2026) == "peak"
    assert derive_drink_status(2020, 2030, 2024, current_year=2028) == "ready"
    assert derive_drink_status(2015, 2020, 2017, current_year=2026) == "past"

    # Full pipeline check on Corsican Vermentino -> Mineral & refreshing + structured window
    kb_stage = KnowledgeStage()
    gen_stage = GenerationStage()
    extraction = ExtractionOutput(
        producer=ConfidenceField(value="San Ghjuvà", confidence=0.95),
        wine_name=ConfidenceField(value="Armunia", confidence=0.95),
        appellation=ConfidenceField(value="Île de Beauté", confidence=0.95),
        vintage=ConfidenceField(value=2025, confidence=0.98),
        grape_varieties=[ConfidenceField(value="Vermentinu", confidence=0.95)],
        wine_type=ConfidenceField(value=WineType.WHITE, confidence=0.98),
    )
    knowledge, _ = kb_stage.run(extraction, None, None)
    resp, _ = gen_stage.run(extraction, None, knowledge, photo_count=2)
    assert resp.summary.vibe_tag == "Mineral & refreshing"
    assert resp.drinking_guide is not None
    assert resp.drinking_guide.drink_window.drink_from_year == 2025
    assert resp.drinking_guide.drink_window.drink_to_year == 2028
    assert resp.drinking_guide.drink_window.peak_year == 2026




