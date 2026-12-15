"""Gemini VLM Integration with Vertex AI / AI Studio Support.

Targets active Gemini multimodal flash models via Google AI Studio Developer API:
- Primary: gemini-3.5-flash (fast ~2-4s response, high optical accuracy)
- Fallbacks: gemini-3.1-flash-lite, gemini-4-hydrogen, gemini-3.6-flash
Configures thinkingBudget: 0 for fast response and structured JSON extraction.
Features pooled HTTP connections, server-side image resizing, exponential backoff retry
on transient HTTP 503/429 spikes, and intelligent fallback when quota is exhausted.
Falls back safely to mock backend when GEMINI_API_KEY is not configured.
"""

from __future__ import annotations
import asyncio
import base64
import io
import logging
import os
import weakref
from pathlib import Path
from typing import Optional, List
import httpx
from PIL import Image, ImageOps
from app.pipeline.extraction import VLMBackend, MockVLMBackend

logger = logging.getLogger(__name__)

# Primary model requested (override via GEMINI_MODEL env var)
DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
FALLBACK_MODELS = ["gemini-3.1-flash-lite", "gemini-4-hydrogen", "gemini-3.6-flash"]

# Conservative USD per 1M tokens (input, output) for cost tracking in scan_events (§2.6).
# Override or recalibrate against Google Cloud Billing invoices.
GEMINI_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "flash-lite": (0.10, 0.40),
    "flash": (0.30, 2.50),
    "pro": (1.25, 10.00),
}


def compute_gemini_cost_usd(
    model: Optional[str],
    prompt_tokens: int,
    output_tokens: int,
    photos: int = 1,
) -> float:
    """Computes scan USD cost from real Gemini usageMetadata tokens (or fallback estimate)."""
    if prompt_tokens <= 0 and output_tokens <= 0:
        if not model or model == "mock":
            return 0.0
        return round(max(1, photos) * 0.00020, 6)

    m = (model or "").lower()
    if "lite" in m:
        in_rate, out_rate = GEMINI_PRICING_PER_1M["flash-lite"]
    elif "pro" in m:
        in_rate, out_rate = GEMINI_PRICING_PER_1M["pro"]
    else:
        in_rate, out_rate = GEMINI_PRICING_PER_1M["flash"]

    cost = (prompt_tokens / 1_000_000.0) * in_rate + (output_tokens / 1_000_000.0) * out_rate
    return round(cost, 6)

MAX_VLM_IMAGE_EDGE = 1280
MIN_RESIZE_BYTES = 250_000
MAX_IMAGE_PIXELS = 25_000_000  # 25 MP ceiling to prevent decompression bombs on 512 MB RAM
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

_LOOP_CLIENTS: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, httpx.AsyncClient] = weakref.WeakKeyDictionary()


def _get_shared_client() -> httpx.AsyncClient:
    """Reuse a persistent httpx.AsyncClient per event loop to avoid repeated TLS handshakes."""
    loop = asyncio.get_running_loop()
    client = _LOOP_CLIENTS.get(loop)
    if client is None or client.is_closed:
        client = httpx.AsyncClient(
            timeout=httpx.Timeout(25.0, connect=6.0),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
        _LOOP_CLIENTS[loop] = client
    return client


def _optimize_image_for_vlm(image_bytes: bytes) -> tuple[bytes, str]:
    """Resize oversized uploads to max 1280px JPEG to reduce VLM payload & latency."""
    mime_type = get_mime_type(image_bytes)
    if len(image_bytes) <= MIN_RESIZE_BYTES:
        return image_bytes, mime_type
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            img = ImageOps.exif_transpose(img)
            w, h = img.size
            if max(w, h) <= MAX_VLM_IMAGE_EDGE and mime_type == "image/jpeg" and len(image_bytes) <= 450_000:
                return image_bytes, mime_type
            if max(w, h) > MAX_VLM_IMAGE_EDGE:
                img.thumbnail((MAX_VLM_IMAGE_EDGE, MAX_VLM_IMAGE_EDGE), Image.Resampling.LANCZOS)
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=82, optimize=True)
            optimized = buf.getvalue()
            if len(optimized) < len(image_bytes):
                return optimized, "image/jpeg"
    except Image.DecompressionBombError:
        raise ValueError("Image pixel dimensions exceed safety limit.")
    except Exception:
        pass
    return image_bytes, mime_type


def get_mime_type(image_bytes: bytes) -> str:
    """Detect MIME type from image magic bytes."""
    if image_bytes.startswith(b"\x89PNG"):
        return "image/png"
    if image_bytes.startswith(b"RIFF") and b"WEBP" in image_bytes[:16]:
        return "image/webp"
    return "image/jpeg"


class GeminiFlashVLM(VLMBackend):
    """Production Gemini Flash client via async REST."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = DEFAULT_MODEL,
    ):
        raw_key = (api_key or os.getenv("GEMINI_API_KEY") or "").strip()
        if raw_key.startswith("GEMINI_API_KEY="):
            raw_key = raw_key.split("=", 1)[1].strip()
        self.api_key = raw_key.strip("\"'") or None
        self.model = model
        self.fallback = MockVLMBackend()
        self.last_call_meta: dict[str, object] = {
            "model": "mock" if not self.api_key else self.model,
            "prompt_tokens": 0,
            "output_tokens": 0,
            "cost_usd": 0.0,
        }

    async def extract_label(
        self,
        image_bytes: bytes,
        prompt: str,
        system_prompt: str,
        model_override: Optional[str] = None,
    ) -> str:
        return await self.extract_labels(
            [image_bytes],
            prompt,
            system_prompt,
            model_override=model_override,
        )

    async def extract_labels(
        self,
        images: List[bytes],
        prompt: str,
        system_prompt: str,
        model_override: Optional[str] = None,
    ) -> str:
        if not self.api_key:
            self.last_call_meta = {
                "model": "mock",
                "prompt_tokens": 0,
                "output_tokens": 0,
                "cost_usd": 0.0,
            }
            # Fallback for local offline tests and development without API key
            return await self.fallback.extract_label(images[0], prompt, system_prompt)

        parts: List[dict] = []
        for image_bytes in images:
            opt_bytes, mime_type = _optimize_image_for_vlm(image_bytes)
            b64_data = base64.b64encode(opt_bytes).decode("utf-8")
            parts.append(
                {
                    "inline_data": {
                        "mime_type": mime_type,
                        "data": b64_data,
                    }
                }
            )
        parts.append({"text": prompt})

        payload = {
            "system_instruction": {
                "parts": [{"text": system_prompt}]
            },
            "contents": [
                {
                    "parts": parts
                }
            ],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.0,
                "maxOutputTokens": 2048,
                "thinkingConfig": {
                    "thinkingBudget": 0
                }
            }
        }

        # Candidate models to try in order (pinned when model_override is requested by cascade)
        if model_override:
            candidate_models = [model_override]
        else:
            candidate_models = list(dict.fromkeys([self.model] + FALLBACK_MODELS))

        client = _get_shared_client()
        last_error: Optional[Exception] = None

        for model_id in candidate_models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent"
            headers = {
                "Content-Type": "application/json",
                "x-goog-api-key": self.api_key,
            }

            max_retries = 2
            for attempt in range(1, max_retries + 1):
                try:
                    resp = await client.post(url, json=payload, headers=headers)
                    if resp.status_code == 200:
                        data = resp.json()
                        usage_meta = data.get("usageMetadata") or {}
                        prompt_tokens = int(usage_meta.get("promptTokenCount") or 0)
                        output_tokens = int(usage_meta.get("candidatesTokenCount") or 0)
                        self.last_call_meta = {
                            "model": model_id,
                            "prompt_tokens": prompt_tokens,
                            "output_tokens": output_tokens,
                            "cost_usd": compute_gemini_cost_usd(
                                model_id, prompt_tokens, output_tokens, photos=len(images)
                            ),
                        }
                        candidates = data.get("candidates", [])
                        if candidates and "content" in candidates[0]:
                            finish_reason = candidates[0].get("finishReason")
                            if finish_reason == "MAX_TOKENS":
                                logger.warning("Gemini (%s) output truncated at maxOutputTokens", model_id)
                            resp_parts = candidates[0]["content"].get("parts", [])
                            if resp_parts and "text" in resp_parts[0]:
                                return resp_parts[0]["text"]
                        return resp.text
                    elif resp.status_code == 404:
                        # Model not found on this endpoint, try next model
                        break
                    elif resp.status_code in (503, 429):
                        wait_s = float(attempt * 2)
                        if resp.status_code == 429:
                            retry_delay = None
                            try:
                                for d in resp.json().get("error", {}).get("details", []):
                                    if "retryDelay" in d:
                                        retry_delay = float(d["retryDelay"].rstrip("s"))
                            except Exception:
                                pass
                            if retry_delay and retry_delay > 60:
                                print(f"[*] Quota limit reached for {model_id} (retryDelay: {retry_delay:.0f}s). Switching to fallback model...")
                                break
                            elif retry_delay:
                                wait_s = max(retry_delay + 0.5, wait_s)

                        print(f"[*] Gemini ({model_id}) returned HTTP {resp.status_code} (attempt {attempt}/{max_retries}). Retrying in {wait_s:.1f}s...")
                        await asyncio.sleep(wait_s)
                        continue
                    elif "API_KEY_SERVICE_BLOCKED" in resp.text:
                        print(f"[!] API_KEY_SERVICE_BLOCKED on generativelanguage for {model_id}")
                        break
                    else:
                        print(f"[!] Gemini ({model_id}) returned HTTP {resp.status_code}: {resp.text[:300]}")
                        last_error = RuntimeError(f"HTTP {resp.status_code}: {resp.text[:200]}")
                        break
                except httpx.TimeoutException:
                    print(f"[*] Gemini call timed out for {model_id} (attempt {attempt}/{max_retries})")
                    last_error = TimeoutError("Gemini VLM extraction timed out.")
                    break
                except httpx.NetworkError as net_err:
                    wait_s = float(attempt * 2)
                    print(f"[*] Network error calling {model_id} (attempt {attempt}/{max_retries}): {net_err}. Retrying in {wait_s:.1f}s...")
                    last_error = net_err
                    await asyncio.sleep(wait_s)

        if last_error:
            raise last_error
        raise RuntimeError(f"Gemini API call failed for models: {candidate_models}")
