"""Stage 1: VLM Extraction Pipeline.

Extracts structured facts from wine bottle images using a Vision-Language Model.
Enforces confidence scoring, explicit nulls, and schema validation.
"""

from __future__ import annotations
import asyncio
from dataclasses import dataclass
import inspect
import json
import logging
import os
import re
import time
from typing import Optional, Protocol, Dict, Any, List, TypeVar
from app.schemas.extraction import ExtractionOutput, ConfidenceField, LabelQuality, WineType
from app.pipeline.prompts import (
    SYSTEM_PROMPT_EXTRACTION,
    build_extraction_user_prompt,
    build_multi_photo_extraction_prompt,
)

logger = logging.getLogger(__name__)
T = TypeVar("T")


class VLMBackend(Protocol):
    """Protocol for pluggable VLM providers (API or local open-weights)."""
    async def extract_label(self, image_bytes: bytes, prompt: str, system_prompt: str) -> str:
        ...


class MockVLMBackend:
    """Deterministic mock backend for testing, eval harnesses, and offline verification."""

    def __init__(self, predefined_responses: Optional[Dict[str, ExtractionOutput]] = None):
        self.predefined_responses = predefined_responses or {}

    async def extract_label(self, image_bytes: bytes, prompt: str, system_prompt: str) -> str:
        # Check if an identifier is embedded or default to a standard high-quality Bordeaux
        key = getattr(self, "current_mock_key", "default_bordeaux")
        if key in self.predefined_responses:
            return self.predefined_responses[key].model_dump_json()

        # Default high-fidelity extraction
        default_output = ExtractionOutput(
            producer=ConfidenceField(value="Château Lynch-Bages", confidence=0.98, source_text="CHÂTEAU LYNCH-BAGES"),
            wine_name=ConfidenceField(value="Grand Cru Classé", confidence=0.90, source_text="GRAND CRU CLASSÉ"),
            cuvee=ConfidenceField(value=None, confidence=0.0, source_text=None),
            grape_varieties=[],  # Intentionally empty: AOC labels omit grapes!
            appellation=ConfidenceField(value="Pauillac", confidence=0.96, source_text="PAUILLAC"),
            region=ConfidenceField(value="Bordeaux", confidence=0.92, source_text="BORDEAUX"),
            country=ConfidenceField(value="France", confidence=0.99, source_text="FRANCE"),
            vintage=ConfidenceField(value=2018, confidence=0.99, source_text="2018"),
            abv=ConfidenceField(value=14.5, confidence=0.95, source_text="14.5% vol"),
            volume_ml=ConfidenceField(value=750, confidence=0.95, source_text="750ml"),
            wine_type=ConfidenceField(value=WineType.RED, confidence=0.95, source_text=None),
            classifications=[
                ConfidenceField(value="Grand Cru Classé", confidence=0.98, source_text="GRAND CRU CLASSÉ"),
                ConfidenceField(value="AOC", confidence=0.95, source_text="APPELLATION PAUILLAC CONTRÔLÉE")
            ],
            barcode=ConfidenceField(value="3348120018012", confidence=0.92, source_text="3348120018012"),
            back_label_text=ConfidenceField(value="Mis en bouteille au château. Elevé en fûts de chêne.", confidence=0.90, source_text="Mis en bouteille..."),
            label_quality=LabelQuality.HIGH,
            raw_ocr_tokens=["CHÂTEAU", "LYNCH-BAGES", "PAUILLAC", "2018", "14.5%", "750ml"],
            uncertainties=["Grape varieties not printed on label (typical for Pauillac AOC)."]
        )
        return default_output.model_dump_json()


def merge_confidence_field(f1: ConfidenceField[T], f2: ConfidenceField[T]) -> ConfidenceField[T]:
    """Arbitrates two readings of the same field, favoring higher calibrated confidence."""
    if f1.value is None and f2.value is not None:
        return f2
    if f2.value is None and f1.value is not None:
        return f1
    return f1 if f1.confidence >= f2.confidence else f2


def merge_extractions(e1: ExtractionOutput, e2: ExtractionOutput) -> ExtractionOutput:
    """Fuses two label extractions (e.g. front label + back label) into a unified factual record."""
    # Merge lists
    grapes_map: Dict[str, ConfidenceField[str]] = {}
    for g in e1.grape_varieties + e2.grape_varieties:
        if g.value:
            key = g.value.lower().strip()
            if key not in grapes_map or g.confidence > grapes_map[key].confidence:
                grapes_map[key] = g

    classes_map: Dict[str, ConfidenceField[str]] = {}
    for c in e1.classifications + e2.classifications:
        if c.value:
            key = c.value.lower().strip()
            if key not in classes_map or c.confidence > classes_map[key].confidence:
                classes_map[key] = c

    # Determine overall quality
    order = [LabelQuality.HIGH, LabelQuality.MEDIUM, LabelQuality.LOW, LabelQuality.UNREADABLE]
    merged_quality = e1.label_quality
    if order.index(e2.label_quality) < order.index(e1.label_quality):
        merged_quality = e2.label_quality

    # Combine OCR tokens and uncertainties without duplicates, filtering resolved notices
    merged_tokens = list(dict.fromkeys(e1.raw_ocr_tokens + e2.raw_ocr_tokens))

    fused_appellation = merge_confidence_field(e1.appellation, e2.appellation)
    fused_region = merge_confidence_field(e1.region, e2.region)
    fused_grapes = list(grapes_map.values())
    fused_vintage = merge_confidence_field(e1.vintage, e2.vintage)
    fused_wine_type = merge_confidence_field(e1.wine_type, e2.wine_type)

    raw_uncertainties = list(dict.fromkeys(e1.uncertainties + e2.uncertainties))
    merged_uncertainties: List[str] = []
    for u in raw_uncertainties:
        ul = u.lower()
        if fused_appellation.is_reliable() and ("no appellation" in ul or ("appellation" in ul and "front label" in ul)):
            continue
        if fused_wine_type.is_reliable() and ("wine type" in ul or "wine color" in ul or "red/white" in ul):
            continue
        if fused_grapes and ("grape" in ul and ("not printed" in ul or "not stated" in ul or "missing" in ul)):
            continue
        if fused_vintage.is_reliable() and ("vintage" in ul and ("not visible" in ul or "missing" in ul)):
            continue
        merged_uncertainties.append(u)

    return ExtractionOutput(
        producer=merge_confidence_field(e1.producer, e2.producer),
        wine_name=merge_confidence_field(e1.wine_name, e2.wine_name),
        cuvee=merge_confidence_field(e1.cuvee, e2.cuvee),
        grape_varieties=fused_grapes,
        appellation=fused_appellation,
        region=fused_region,
        country=merge_confidence_field(e1.country, e2.country),
        vintage=fused_vintage,
        abv=merge_confidence_field(e1.abv, e2.abv),
        volume_ml=merge_confidence_field(e1.volume_ml, e2.volume_ml),
        wine_type=fused_wine_type,
        classifications=list(classes_map.values()),
        barcode=merge_confidence_field(e1.barcode, e2.barcode),
        back_label_text=merge_confidence_field(e1.back_label_text, e2.back_label_text),
        label_quality=merged_quality,
        raw_ocr_tokens=merged_tokens,
        uncertainties=merged_uncertainties,
    )


def _strip_json_fences(raw_str: str) -> str:
    cleaned = raw_str.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _salvage_truncated_json(raw_str: str) -> Optional[Dict[str, Any]]:
    """Attempts to recover complete top-level fields from a truncated JSON object."""
    start = raw_str.find("{")
    if start == -1:
        return None
    text = raw_str[start:]
    for idx in range(len(text) - 1, 0, -1):
        ch = text[idx]
        if ch in (",", "}", "]"):
            prefix = (text[:idx] if ch == "," else text[: idx + 1]).rstrip().rstrip(",")
            for suffix in ("", "}", "]}", "}}"):
                try:
                    parsed = json.loads(prefix + suffix)
                    if isinstance(parsed, dict) and parsed:
                        return parsed
                except json.JSONDecodeError:
                    continue
    return None


def _sanitize_uncertainties(items: List[str]) -> List[str]:
    """Strips URLs and control characters from VLM-supplied uncertainty notices."""
    cleaned: List[str] = []
    for raw in items:
        if not raw:
            continue
        text = re.sub(r"https?://\S+", "", str(raw))
        text = re.sub(r"[\x00-\x1f\x7f]+", " ", text)
        text = re.sub(r"\s+", " ", text).strip()[:240]
        if text and text not in cleaned:
            cleaned.append(text)
    return cleaned


@dataclass
class ExtractionMeta:
    """Telemetry captured during Stage 1 VLM extraction."""
    model_used: Optional[str] = None
    prompt_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    escalated: bool = False
    salvaged: bool = False


def parse_cascade_models(raw: Optional[str] = None) -> List[str]:
    """Parses GEMINI_MODEL_CASCADE (e.g. 'gemini-3.1-flash-lite,gemini-3.5-flash'). Empty = off."""
    value = raw if raw is not None else os.getenv("GEMINI_MODEL_CASCADE", "")
    models = [m.strip() for m in value.split(",") if m.strip()]
    return list(dict.fromkeys(models))


def should_escalate_extraction(
    parsed: ExtractionOutput,
    ok: bool,
    salvaged: bool,
    min_conf: Optional[float] = None,
) -> bool:
    """F23 escalation rule: escalate to stronger model when extraction looks weak or truncated.

    Triggers when:
    - JSON parse failed or required truncation salvage
    - Neither producer nor appellation was reliably read
    - Mean confidence across present core fields is below GEMINI_ESCALATE_BELOW_CONF (default 0.65)
    """
    threshold = (
        min_conf
        if min_conf is not None
        else float(os.getenv("GEMINI_ESCALATE_BELOW_CONF", "0.65"))
    )
    if not ok or salvaged:
        return True
    if not parsed.producer.is_reliable() and not parsed.appellation.is_reliable():
        return True

    core_fields = [parsed.producer, parsed.wine_name, parsed.appellation, parsed.vintage]
    present_confs = [f.confidence for f in core_fields if f.value is not None]
    if not present_confs:
        return True
    mean_conf = sum(present_confs) / len(present_confs)
    return mean_conf < threshold


def _parse_extraction_output_detailed(raw_json_str: str) -> tuple[ExtractionOutput, bool, bool]:
    """Parses raw VLM JSON into ExtractionOutput with fenced & truncated-JSON recovery.

    Returns (extraction, fully_parsed, salvaged).
    """
    cleaned = _strip_json_fences(raw_json_str)
    try:
        parsed = ExtractionOutput.model_validate_json(cleaned)
        parsed.uncertainties = _sanitize_uncertainties(parsed.uncertainties)
        return parsed, True, False
    except Exception as first_err:
        # Try extracting JSON dict directly or salvaging complete fields if truncated
        salvaged = _salvage_truncated_json(cleaned)
        if salvaged:
            try:
                parsed = ExtractionOutput.model_validate(salvaged)
                parsed.uncertainties = _sanitize_uncertainties(parsed.uncertainties)
                logger.warning("Recovered partial ExtractionOutput from truncated VLM JSON: %s", first_err)
                return parsed, True, True
            except Exception as salvage_err:
                logger.warning("Salvaged JSON still failed validation: %s", salvage_err)
        else:
            logger.warning("Failed to parse structured VLM output: %s", first_err)

    return (
        ExtractionOutput(
            label_quality=LabelQuality.UNREADABLE,
            uncertainties=["Some label details could not be fully read; a clearer photo may improve results."],
        ),
        False,
        False,
    )


def _parse_extraction_output(raw_json_str: str) -> tuple[ExtractionOutput, bool]:
    """Backwards-compatible wrapper returning (extraction, fully_parsed)."""
    parsed, ok, _ = _parse_extraction_output_detailed(raw_json_str)
    return parsed, ok


def _supports_model_override(fn: Any) -> bool:
    try:
        return "model_override" in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False


class ExtractionStage:
    """Coordinates optical extraction with schema validation, error fallback, cascade, and multi-photo fusion."""

    def __init__(
        self,
        backend: Optional[VLMBackend] = None,
        cascade_models: Optional[List[str]] = None,
        escalate_below_conf: Optional[float] = None,
    ):
        self.backend = backend or MockVLMBackend()
        self._explicit_cascade = cascade_models
        self._escalate_below_conf = escalate_below_conf
        self.last_meta = ExtractionMeta()

    def _get_cascade_models(self) -> List[str]:
        if self._explicit_cascade is not None:
            return list(self._explicit_cascade)
        return parse_cascade_models()

    def _read_backend_meta(self) -> tuple[Optional[str], int, int, float]:
        meta = getattr(self.backend, "last_call_meta", None)
        if isinstance(meta, dict):
            return (
                str(meta.get("model")) if meta.get("model") else None,
                int(meta.get("prompt_tokens") or 0),
                int(meta.get("output_tokens") or 0),
                float(meta.get("cost_usd") or 0.0),
            )
        return ("mock" if isinstance(self.backend, MockVLMBackend) else None, 0, 0, 0.0)

    async def _invoke_with_cascade(
        self,
        images: List[bytes],
        prompt: str,
    ) -> tuple[ExtractionOutput, bool, ExtractionMeta]:
        extract_labels_fn = getattr(self.backend, "extract_labels", None)
        use_multi = callable(extract_labels_fn) and (len(images) > 1 or _supports_model_override(extract_labels_fn))
        call_fn = extract_labels_fn if use_multi else self.backend.extract_label

        cascade = self._get_cascade_models()
        can_cascade = len(cascade) >= 2 and _supports_model_override(call_fn)

        total_prompt = 0
        total_output = 0
        total_cost = 0.0
        final_model: Optional[str] = None
        escalated = False

        models_to_try: List[Optional[str]] = cascade if can_cascade else [None]
        parsed = ExtractionOutput(label_quality=LabelQuality.UNREADABLE)
        ok = False
        salvaged = False

        for idx, model_name in enumerate(models_to_try):
            if idx > 0:
                escalated = True
                logger.info("F23 cascade escalating from %s to %s", models_to_try[idx - 1], model_name)

            if use_multi:
                kwargs: Dict[str, Any] = {
                    "images": images,
                    "prompt": prompt,
                    "system_prompt": SYSTEM_PROMPT_EXTRACTION,
                }
            else:
                kwargs = {
                    "image_bytes": images[0],
                    "prompt": prompt,
                    "system_prompt": SYSTEM_PROMPT_EXTRACTION,
                }
            if model_name is not None:
                kwargs["model_override"] = model_name

            raw_json_str = await call_fn(**kwargs)
            m_used, p_tok, o_tok, cost = self._read_backend_meta()
            final_model = m_used or model_name or final_model
            total_prompt += p_tok
            total_output += o_tok
            total_cost += cost

            parsed, ok, salvaged = _parse_extraction_output_detailed(raw_json_str)
            if not can_cascade or idx == len(models_to_try) - 1:
                break
            if not should_escalate_extraction(parsed, ok, salvaged, min_conf=self._escalate_below_conf):
                break

        meta = ExtractionMeta(
            model_used=final_model,
            prompt_tokens=total_prompt,
            output_tokens=total_output,
            cost_usd=round(total_cost, 6),
            escalated=escalated,
            salvaged=salvaged,
        )
        return parsed, ok, meta

    async def run(self, image_bytes: bytes, additional_context: str = "") -> tuple[ExtractionOutput, float]:
        start = time.perf_counter()
        user_prompt = build_extraction_user_prompt(additional_context)
        parsed, _, meta = await self._invoke_with_cascade([image_bytes], user_prompt)
        self.last_meta = meta
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        return parsed, elapsed_ms

    async def run_multiple(self, images: List[bytes], contexts: Optional[List[str]] = None) -> tuple[ExtractionOutput, float]:
        """Runs extractions across multiple images (e.g. front + back label) and fuses facts."""
        if not images:
            self.last_meta = ExtractionMeta()
            return ExtractionOutput(label_quality=LabelQuality.UNREADABLE), 0.0

        if len(images) == 1:
            ctx = contexts[0] if contexts else ""
            return await self.run(images[0], ctx)

        wall_start = time.perf_counter()

        # Prefer a single unified multi-image VLM call when supported (faster & cross-references front+back)
        extract_labels_fn = getattr(self.backend, "extract_labels", None)
        if callable(extract_labels_fn):
            multi_prompt = build_multi_photo_extraction_prompt(len(images), contexts)
            parsed, ok, meta = await self._invoke_with_cascade(images, multi_prompt)
            if ok and parsed.label_quality != LabelQuality.UNREADABLE:
                self.last_meta = meta
                wall_ms = (time.perf_counter() - wall_start) * 1000.0
                return parsed, wall_ms
            logger.warning("Unified multi-photo extraction incomplete; falling back to per-photo fusion.")

        tasks = [
            self._invoke_with_cascade(
                [img],
                build_extraction_user_prompt(
                    contexts[idx] if contexts and idx < len(contexts) else f"Photo {idx + 1}"
                ),
            )
            for idx, img in enumerate(images)
        ]
        results = await asyncio.gather(*tasks)
        extractions = [ext for ext, _, _ in results]
        metas = [m for _, _, m in results]
        wall_ms = (time.perf_counter() - wall_start) * 1000.0

        self.last_meta = ExtractionMeta(
            model_used=metas[-1].model_used if metas else None,
            prompt_tokens=sum(m.prompt_tokens for m in metas),
            output_tokens=sum(m.output_tokens for m in metas),
            cost_usd=round(sum(m.cost_usd for m in metas), 6),
            escalated=any(m.escalated for m in metas),
            salvaged=any(m.salvaged for m in metas),
        )

        # Fuse sequentially
        fused = extractions[0]
        for next_ext in extractions[1:]:
            fused = merge_extractions(fused, next_ext)

        return fused, wall_ms
