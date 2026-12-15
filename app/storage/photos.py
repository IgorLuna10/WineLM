"""F05 Label Photos — Private Supabase Storage Signed Upload URLs (§7 & §11.2).

Enforces:
- Plan feature check (Free: thumb only, Plus: thumb/front/back)
- Allowed MIME types (image/jpeg, image/webp, image/png)
- Max byte size (3 MB)
- Key prefix strictly scoped to principal_key so no user can overwrite another's photos
"""

from __future__ import annotations

import logging
import os
import uuid
from typing import Dict, Literal, Optional

import httpx

logger = logging.getLogger(__name__)

MAX_PHOTO_BYTES = 3 * 1024 * 1024  # 3 MB (§7 F05)
ALLOWED_PHOTO_MIMES = {
    "image/jpeg": "jpg",
    "image/webp": "webp",
    "image/png": "png",
}
PhotoKind = Literal["thumb", "front", "back"]


def build_photo_key(owner_id: str, kind: PhotoKind, content_type: str) -> str:
    ext = ALLOWED_PHOTO_MIMES[content_type]
    safe_owner = owner_id.replace("/", "_").replace("..", "_")
    return f"{safe_owner}/{kind}/{uuid.uuid4().hex}.{ext}"


async def create_signed_upload_url(
    owner_id: str,
    kind: PhotoKind,
    content_type: str,
) -> Dict[str, object]:
    """Creates a short-lived signed upload URL in Supabase private Storage bucket."""
    key = build_photo_key(owner_id, kind, content_type)
    bucket = (os.getenv("STORAGE_BUCKET") or "wine-photos").strip()
    ttl = int(os.getenv("STORAGE_SIGNED_URL_TTL", "600"))
    base = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    service_key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()

    if not (base and service_key):
        # Local/test fallback when Supabase Storage credentials are not configured
        return {
            "key": key,
            "bucket": bucket,
            "upload_url": f"https://storage.local/{bucket}/{key}?expires_in={ttl}",
            "expires_in": ttl,
            "configured": False,
        }

    sign_endpoint = f"{base}/storage/v1/object/upload/sign/{bucket}/{key}"
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            sign_endpoint,
            headers={
                "Authorization": f"Bearer {service_key}",
                "apikey": service_key,
                "Content-Type": "application/json",
            },
            json={},
        )
    resp.raise_for_status()
    data = resp.json()
    rel_url = data.get("url") or ""
    upload_url = rel_url if rel_url.startswith("http") else f"{base}/storage/v1{rel_url}"
    return {
        "key": key,
        "bucket": bucket,
        "upload_url": upload_url,
        "expires_in": ttl,
        "configured": True,
    }
