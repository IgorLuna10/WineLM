"""PostgreSQL (Supabase) User Data Store (Phase 0 & Phase 1).

Activated automatically when DATABASE_URL starts with postgres:// or postgresql://.
Replaces ephemeral local userdata.sqlite while keeping read-only wines.sqlite bundled.
All queries are strictly owner-scoped by user_id (for authenticated users) or
(device_id AND user_id IS NULL) for guests to prevent IDOR across shared devices.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.pipeline.drink_window import derive_drink_status


class DeviceAlreadyClaimedError(Exception):
    """Raised when a device's guest data has already been claimed by another user."""


class RevisionConflictError(Exception):
    """Raised when an optimistic concurrency If-Match rev header is stale (§F04)."""

    def __init__(self, current_rev: int):
        super().__init__(f"Stale revision (current rev={current_rev})")
        self.current_rev = current_rev


def _pg_owner_clause(device_id: Optional[str], user_id: Optional[str]) -> Tuple[str, List[Any]]:
    if user_id:
        return "user_id = %s", [user_id]
    return "device_id = %s AND user_id IS NULL", [device_id or "legacy"]


class PostgresUserStore:
    """Persistent PostgreSQL/Supabase store for profiles, devices, history, cellar, journal, and telemetry."""

    def __init__(self, dsn: str):
        import psycopg
        from psycopg.rows import dict_row

        self._psycopg = psycopg
        self._dict_row = dict_row
        self.dsn = dsn
        self._init_schema()

    def _connect(self):
        # prepare_threshold=None disables server-side prepared statements, required for
        # Supabase PgBouncer / Supavisor transaction-mode connection pooling (§4.1).
        return self._psycopg.connect(
            self.dsn,
            row_factory=self._dict_row,
            prepare_threshold=None,
        )

    def _init_schema(self) -> None:
        schema_path = Path(__file__).resolve().parent / "postgres_schema.sql"
        sql = schema_path.read_text(encoding="utf-8")
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(sql)
            con.commit()

    @staticmethod
    def _iso(val: Any) -> Optional[str]:
        if val is None:
            return None
        if hasattr(val, "isoformat"):
            return val.isoformat()
        return str(val)

    @classmethod
    def _hydrate_cellar_row(cls, row: Dict[str, Any]) -> Dict[str, Any]:
        d = dict(row)
        d["created_at"] = cls._iso(d.get("created_at"))
        d["updated_at"] = cls._iso(d.get("updated_at"))
        raw_tags = d.pop("tags_json", None)
        if isinstance(raw_tags, list):
            tags = raw_tags
        elif isinstance(raw_tags, str):
            try:
                tags = json.loads(raw_tags)
            except Exception:
                tags = []
        else:
            tags = []
        d["tags"] = [str(t)[:40] for t in tags if t]
        d["status"] = d.get("status") or "in_cellar"
        d["rev"] = int(d.get("rev") or 1)
        d["remind"] = bool(d.get("remind"))
        raw_profile = d.get("profile_json")
        if isinstance(raw_profile, str):
            try:
                d["profile_json"] = json.loads(raw_profile)
            except Exception:
                d["profile_json"] = None
        d["drink_status"] = derive_drink_status(
            d.get("drink_from_year"),
            d.get("drink_to_year"),
            d.get("peak_year"),
        )
        return d

    @classmethod
    def _hydrate_profile_row(cls, row: Dict[str, Any]) -> Dict[str, Any]:
        d = dict(row)
        d["created_at"] = cls._iso(d.get("created_at"))
        d["updated_at"] = cls._iso(d.get("updated_at"))
        d["deleted_at"] = cls._iso(d.get("deleted_at"))
        flags = d.get("onboarding_flags")
        if isinstance(flags, str):
            try:
                d["onboarding_flags"] = json.loads(flags)
            except Exception:
                d["onboarding_flags"] = {}
        elif flags is None:
            d["onboarding_flags"] = {}
        return d

    # -------------------------------------------------------------
    # Profiles, Devices & Guest -> User Claim (Phase 1)
    # -------------------------------------------------------------
    def ensure_profile(self, user_id: str, email: Optional[str] = None) -> Dict[str, Any]:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO profiles (id, email, updated_at)
                    VALUES (%s, %s, NOW())
                    ON CONFLICT (id) DO UPDATE SET
                        email = COALESCE(EXCLUDED.email, profiles.email),
                        updated_at = NOW()
                    RETURNING *
                    """,
                    (user_id, email),
                )
                row = cur.fetchone()
            con.commit()
        return self._hydrate_profile_row(row)

    def get_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute("SELECT * FROM profiles WHERE id = %s AND deleted_at IS NULL", (user_id,))
                row = cur.fetchone()
        return self._hydrate_profile_row(row) if row else None

    def update_profile(self, user_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        allowed = {"display_name", "locale", "units", "onboarding_flags"}
        set_parts: List[str] = []
        values: List[Any] = []
        for k, v in updates.items():
            if k not in allowed:
                continue
            if k == "onboarding_flags":
                set_parts.append("onboarding_flags = %s::jsonb")
                values.append(json.dumps(v or {}))
            else:
                set_parts.append(f"{k} = %s")
                values.append(v)

        if not set_parts:
            return self.get_profile(user_id)

        set_parts.append("updated_at = NOW()")
        values.append(user_id)
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    f"UPDATE profiles SET {', '.join(set_parts)} WHERE id = %s AND deleted_at IS NULL RETURNING *",
                    tuple(values),
                )
                row = cur.fetchone()
            con.commit()
        return self._hydrate_profile_row(row) if row else None

    def set_apple_refresh_token(self, user_id: str, encrypted_token: str) -> None:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    "UPDATE profiles SET apple_refresh_token_enc = %s, updated_at = NOW() WHERE id = %s",
                    (encrypted_token, user_id),
                )
            con.commit()

    def touch_device(
        self,
        device_id: str,
        *,
        user_id: Optional[str] = None,
        app_version: Optional[str] = None,
        os_version: Optional[str] = None,
    ) -> None:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO devices (device_id, user_id, first_seen, last_seen, app_version, os_version)
                    VALUES (%s, %s, NOW(), NOW(), %s, %s)
                    ON CONFLICT (device_id) DO UPDATE SET
                        user_id = COALESCE(EXCLUDED.user_id, devices.user_id),
                        last_seen = NOW(),
                        app_version = COALESCE(EXCLUDED.app_version, devices.app_version),
                        os_version = COALESCE(EXCLUDED.os_version, devices.os_version)
                    """,
                    (device_id, user_id, app_version, os_version),
                )
            con.commit()

    def claim_device_data(self, user_id: str, device_id: str) -> Dict[str, Any]:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO devices (device_id, user_id, first_seen, last_seen)
                    VALUES (%s, %s, NOW(), NOW())
                    ON CONFLICT (device_id) DO NOTHING
                    """,
                    (device_id, user_id),
                )
                cur.execute("SELECT claimed_by_user_id FROM devices WHERE device_id = %s FOR UPDATE", (device_id,))
                row = cur.fetchone()
                claimed_by = row["claimed_by_user_id"] if row else None
                if claimed_by and claimed_by != user_id:
                    con.rollback()
                    raise DeviceAlreadyClaimedError("Device data was already claimed by another account.")

                already_claimed = claimed_by == user_id
                cur.execute(
                    "UPDATE scan_history SET user_id = %s WHERE device_id = %s AND user_id IS NULL",
                    (user_id, device_id),
                )
                moved_scans = cur.rowcount

                cur.execute(
                    "UPDATE cellar_bottles SET user_id = %s WHERE device_id = %s AND user_id IS NULL",
                    (user_id, device_id),
                )
                moved_cellar = cur.rowcount

                cur.execute(
                    "UPDATE journal_entries SET user_id = %s WHERE device_id = %s AND user_id IS NULL",
                    (user_id, device_id),
                )
                moved_journal = cur.rowcount

                cur.execute(
                    "UPDATE devices SET user_id = %s, claimed_by_user_id = %s, last_seen = NOW() WHERE device_id = %s",
                    (user_id, user_id, device_id),
                )
            con.commit()

        return {
            "moved_scans": moved_scans,
            "moved_cellar": moved_cellar,
            "moved_journal": moved_journal,
            "already_claimed": already_claimed,
        }

    def export_user_data(self, user_id: str) -> Dict[str, Any]:
        profile = self.get_profile(user_id)
        if profile:
            profile.pop("apple_refresh_token_enc", None)
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    "SELECT * FROM scan_history WHERE user_id = %s ORDER BY created_at DESC",
                    (user_id,),
                )
                scans = []
                for r in cur.fetchall():
                    item = dict(r)
                    item["created_at"] = self._iso(item.get("created_at"))
                    scans.append(item)

                cur.execute(
                    "SELECT * FROM cellar_bottles WHERE user_id = %s ORDER BY created_at DESC",
                    (user_id,),
                )
                cellar = [self._hydrate_cellar_row(r) for r in cur.fetchall()]

                cur.execute(
                    "SELECT * FROM journal_entries WHERE user_id = %s ORDER BY consumed_at DESC",
                    (user_id,),
                )
                journal = []
                for r in cur.fetchall():
                    item = dict(r)
                    item["consumed_at"] = self._iso(item.get("consumed_at"))
                    item["created_at"] = self._iso(item.get("created_at"))
                    journal.append(item)

        return {
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "profile": profile,
            "scan_history": scans,
            "cellar_bottles": cellar,
            "journal_entries": journal,
        }

    def delete_user_account_data(self, user_id: str) -> Optional[str]:
        """Deletes all rows owned by user_id and returns encrypted Apple refresh token (if any) for revocation."""
        encrypted_apple_token: Optional[str] = None
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute("SELECT apple_refresh_token_enc FROM profiles WHERE id = %s", (user_id,))
                row = cur.fetchone()
                if row:
                    encrypted_apple_token = row.get("apple_refresh_token_enc")

                cur.execute("DELETE FROM scan_history WHERE user_id = %s", (user_id,))
                cur.execute("DELETE FROM cellar_bottles WHERE user_id = %s", (user_id,))
                cur.execute("DELETE FROM journal_entries WHERE user_id = %s", (user_id,))
                cur.execute("DELETE FROM entitlements WHERE user_id = %s", (user_id,))
                cur.execute(
                    "UPDATE devices SET user_id = NULL, claimed_by_user_id = NULL WHERE user_id = %s OR claimed_by_user_id = %s",
                    (user_id, user_id),
                )
                cur.execute("DELETE FROM profiles WHERE id = %s", (user_id,))
            con.commit()
        return encrypted_apple_token

    # -------------------------------------------------------------
    # Scan History
    # -------------------------------------------------------------
    def record_scan(
        self,
        response_dict: Dict[str, Any],
        barcode: Optional[str] = None,
        device_id: str = "legacy",
        user_id: Optional[str] = None,
    ) -> str:
        scan_id = f"scan_{uuid.uuid4().hex[:12]}"
        summary = response_dict.get("summary") or {}
        headline = summary.get("headline", "Unknown Bottle")
        tier = summary.get("tier")
        if hasattr(tier, "value"):
            tier = tier.value
        producer = (summary.get("match_info") or {}).get("canonical_producer")
        wine_name = (summary.get("match_info") or {}).get("canonical_wine_name")
        vintage = summary.get("vintage")

        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO scan_history (
                        id, device_id, user_id, barcode, canonical_producer, canonical_wine_name,
                        vintage, tier, headline, response_json
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                    """,
                    (
                        scan_id,
                        device_id or "account",
                        user_id,
                        barcode,
                        producer,
                        wine_name,
                        vintage,
                        str(tier) if tier else None,
                        headline,
                        json.dumps(response_dict),
                    ),
                )
            con.commit()
        return scan_id

    def get_scan_history(
        self,
        device_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        user_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        where_owner, owner_params = _pg_owner_clause(device_id, user_id)
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT id, device_id, user_id, created_at, barcode, canonical_producer,
                           canonical_wine_name, vintage, tier, headline
                    FROM scan_history
                    WHERE {where_owner}
                    ORDER BY created_at DESC
                    LIMIT %s OFFSET %s
                    """,
                    (*owner_params, limit, offset),
                )
                rows = cur.fetchall()
        for r in rows:
            r["created_at"] = self._iso(r.get("created_at"))
        return rows

    def get_scan_by_id(
        self,
        scan_id: str,
        device_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        where_owner, owner_params = _pg_owner_clause(device_id, user_id)
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    f"SELECT * FROM scan_history WHERE id = %s AND {where_owner}",
                    (scan_id, *owner_params),
                )
                row = cur.fetchone()
        if not row:
            return None
        row["created_at"] = self._iso(row.get("created_at"))
        resp_val = row.get("response_json")
        row["response"] = resp_val if isinstance(resp_val, dict) else json.loads(resp_val or "{}")
        return row

    # -------------------------------------------------------------
    # Cellar 2.0 & Journal
    # -------------------------------------------------------------
    def add_cellar_bottle(
        self,
        bottle: Dict[str, Any],
        device_id: str = "legacy",
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        bottle_id = bottle.get("id") or f"btl_{uuid.uuid4().hex[:12]}"
        tags = [str(t).strip()[:40] for t in (bottle.get("tags") or []) if str(t).strip()][:15]
        status = bottle.get("status") or "in_cellar"
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO cellar_bottles (
                        id, device_id, user_id, wine_id, updated_at, canonical_producer, canonical_wine_name,
                        cuvee, vintage, appellation, wine_type, bottle_count, storage_location,
                        user_notes, drink_window, drink_from_year, drink_to_year, peak_year,
                        status, tags_json, rev, profile_json, purchase_price, purchase_currency,
                        purchase_date, purchase_place, rating, remind,
                        photo_thumb_key, photo_front_key, photo_back_key
                    ) VALUES (
                        %s, %s, %s, %s, NOW(), %s, %s,
                        %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s,
                        %s, %s::jsonb, 1, %s::jsonb, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s
                    )
                    ON CONFLICT (id) DO UPDATE SET
                        updated_at = NOW(),
                        rev = cellar_bottles.rev + 1,
                        bottle_count = EXCLUDED.bottle_count,
                        storage_location = EXCLUDED.storage_location,
                        user_notes = EXCLUDED.user_notes,
                        status = EXCLUDED.status,
                        tags_json = EXCLUDED.tags_json
                    RETURNING *
                    """,
                    (
                        bottle_id,
                        device_id or "account",
                        user_id,
                        bottle.get("wine_id"),
                        bottle.get("canonical_producer", "Unknown Estate"),
                        bottle.get("canonical_wine_name", "Unknown Wine"),
                        bottle.get("cuvee"),
                        bottle.get("vintage"),
                        bottle.get("appellation"),
                        bottle.get("wine_type"),
                        bottle.get("bottle_count", 1),
                        bottle.get("storage_location"),
                        bottle.get("user_notes"),
                        bottle.get("drink_window"),
                        bottle.get("drink_from_year"),
                        bottle.get("drink_to_year"),
                        bottle.get("peak_year"),
                        status,
                        json.dumps(tags),
                        json.dumps(bottle.get("profile_json")) if bottle.get("profile_json") is not None else None,
                        bottle.get("purchase_price"),
                        bottle.get("purchase_currency"),
                        bottle.get("purchase_date"),
                        bottle.get("purchase_place"),
                        bottle.get("rating"),
                        bool(bottle.get("remind", False)),
                        bottle.get("photo_thumb_key"),
                        bottle.get("photo_front_key"),
                        bottle.get("photo_back_key"),
                    ),
                )
                saved = cur.fetchone()
            con.commit()
        return self._hydrate_cellar_row(saved)

    def get_cellar_bottles(
        self,
        device_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        status: Optional[str] = None,
        drink_status: Optional[str] = None,
        q: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        where_owner, params = _pg_owner_clause(device_id, user_id)
        clauses = [where_owner]
        if status and status != "all":
            clauses.append("status = %s")
            params.append(status)
        if q and q.strip():
            like = f"%{q.strip().lower()}%"
            clauses.append(
                "(LOWER(canonical_producer) LIKE %s OR LOWER(canonical_wine_name) LIKE %s "
                "OR LOWER(COALESCE(appellation, '')) LIKE %s OR LOWER(COALESCE(storage_location, '')) LIKE %s "
                "OR LOWER(tags_json::text) LIKE %s)"
            )
            params.extend([like, like, like, like, like])

        where_sql = " AND ".join(clauses)
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    f"SELECT * FROM cellar_bottles WHERE {where_sql} ORDER BY created_at DESC LIMIT %s OFFSET %s",
                    (*params, limit, offset),
                )
                hydrated = [self._hydrate_cellar_row(r) for r in cur.fetchall()]

        if drink_status and drink_status != "all":
            hydrated = [b for b in hydrated if b["drink_status"] == drink_status]
        return hydrated

    def update_cellar_bottle(
        self,
        bottle_id: str,
        device_id: Optional[str],
        updates: Dict[str, Any],
        user_id: Optional[str] = None,
        expected_rev: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        allowed = {
            "bottle_count", "storage_location", "user_notes", "drink_window",
            "drink_from_year", "drink_to_year", "peak_year", "status", "tags",
            "purchase_price", "purchase_currency", "purchase_date", "purchase_place",
            "rating", "remind", "photo_thumb_key", "photo_front_key", "photo_back_key",
        }
        set_parts: List[str] = []
        values: List[Any] = []
        for k, v in updates.items():
            if k not in allowed:
                continue
            if k == "tags":
                clean_tags = [str(t).strip()[:40] for t in (v or []) if str(t).strip()][:15]
                set_parts.append("tags_json = %s::jsonb")
                values.append(json.dumps(clean_tags))
            elif k == "remind":
                set_parts.append("remind = %s")
                values.append(bool(v))
            else:
                set_parts.append(f"{k} = %s")
                values.append(v)

        where_owner, owner_params = _pg_owner_clause(device_id, user_id)
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    f"SELECT * FROM cellar_bottles WHERE id = %s AND {where_owner} FOR UPDATE",
                    (bottle_id, *owner_params),
                )
                existing = cur.fetchone()
                if not existing:
                    return None
                current_rev = int(existing.get("rev") or 1)
                if expected_rev is not None and current_rev != expected_rev:
                    con.rollback()
                    raise RevisionConflictError(current_rev)
                if not set_parts:
                    return self._hydrate_cellar_row(existing)

                set_parts.append("rev = rev + 1")
                set_parts.append("updated_at = NOW()")
                values.extend([bottle_id, *owner_params])
                cur.execute(
                    f"UPDATE cellar_bottles SET {', '.join(set_parts)} WHERE id = %s AND {where_owner} RETURNING *",
                    tuple(values),
                )
                row = cur.fetchone()
            con.commit()
        return self._hydrate_cellar_row(row) if row else None

    def consume_cellar_bottle(
        self,
        bottle_id: str,
        device_id: Optional[str],
        quantity: int = 1,
        note: Optional[str] = None,
        occasion: Optional[str] = None,
        rating_private: Optional[int] = None,
        user_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        where_owner, owner_params = _pg_owner_clause(device_id, user_id)
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    f"SELECT * FROM cellar_bottles WHERE id = %s AND {where_owner} FOR UPDATE",
                    (bottle_id, *owner_params),
                )
                row = cur.fetchone()
                if not row:
                    return None

                current_qty = int(row["bottle_count"] or 0)
                new_qty = max(0, current_qty - max(1, int(quantity)))
                new_status = "consumed" if new_qty == 0 else (row["status"] or "in_cellar")

                cur.execute(
                    f"UPDATE cellar_bottles SET bottle_count = %s, status = %s, updated_at = NOW() "
                    f"WHERE id = %s AND {where_owner} RETURNING *",
                    (new_qty, new_status, bottle_id, *owner_params),
                )
                updated_row = cur.fetchone()

                journal_entry = None
                has_journal = any(x is not None and str(x).strip() != "" for x in (note, occasion, rating_private))
                if has_journal:
                    entry_id = f"jrn_{uuid.uuid4().hex[:12]}"
                    headline = f"{row['canonical_producer']} {row['canonical_wine_name']}".strip()
                    cur.execute(
                        """
                        INSERT INTO journal_entries (
                            id, device_id, user_id, bottle_id, wine_headline, vintage,
                            occasion, rating_private, note
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING *
                        """,
                        (
                            entry_id,
                            device_id or "account",
                            user_id,
                            bottle_id,
                            headline,
                            row["vintage"],
                            occasion.strip() if occasion else None,
                            rating_private,
                            note.strip() if note else None,
                        ),
                    )
                    jrow = cur.fetchone()
                    if jrow:
                        jrow["consumed_at"] = self._iso(jrow.get("consumed_at"))
                        jrow["created_at"] = self._iso(jrow.get("created_at"))
                        journal_entry = dict(jrow)
            con.commit()
        return {"bottle": self._hydrate_cellar_row(updated_row), "journal_entry": journal_entry}

    def get_cellar_stats(
        self,
        device_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        bottles = self.get_cellar_bottles(device_id=device_id, user_id=user_id, limit=500)
        by_type: Dict[str, int] = {}
        by_drink_status: Dict[str, int] = {}
        total_bottles = 0
        active_entries = 0
        consumed_count = 0
        wishlist_count = 0

        for b in bottles:
            st = b.get("status") or "in_cellar"
            if st == "consumed":
                consumed_count += 1
                continue
            if st == "wishlist":
                wishlist_count += 1
                continue
            active_entries += 1
            qty = int(b.get("bottle_count") or 0)
            total_bottles += qty
            wt = (b.get("wine_type") or "other").lower()
            by_type[wt] = by_type.get(wt, 0) + qty
            ds = b.get("drink_status") or "unknown"
            by_drink_status[ds] = by_drink_status.get(ds, 0) + qty

        return {
            "total_entries": active_entries,
            "total_bottles": total_bottles,
            "by_type": by_type,
            "by_drink_status": by_drink_status,
            "consumed_count": consumed_count,
            "wishlist_count": wishlist_count,
        }

    def get_journal_entries(
        self,
        device_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        user_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        where_owner, owner_params = _pg_owner_clause(device_id, user_id)
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    f"SELECT * FROM journal_entries WHERE {where_owner} ORDER BY consumed_at DESC LIMIT %s OFFSET %s",
                    (*owner_params, limit, offset),
                )
                rows = cur.fetchall()
        for r in rows:
            r["consumed_at"] = self._iso(r.get("consumed_at"))
            r["created_at"] = self._iso(r.get("created_at"))
        return rows

    def delete_journal_entry(
        self,
        entry_id: str,
        device_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> bool:
        where_owner, owner_params = _pg_owner_clause(device_id, user_id)
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    f"DELETE FROM journal_entries WHERE id = %s AND {where_owner}",
                    (entry_id, *owner_params),
                )
                deleted = cur.rowcount > 0
            con.commit()
        return deleted

    def count_cellar_bottles(
        self,
        device_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> int:
        where_owner, owner_params = _pg_owner_clause(device_id, user_id)
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    f"SELECT COUNT(*) AS cnt FROM cellar_bottles WHERE {where_owner}",
                    tuple(owner_params),
                )
                return int(cur.fetchone()["cnt"])

    def delete_cellar_bottle(
        self,
        bottle_id: str,
        device_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> bool:
        where_owner, owner_params = _pg_owner_clause(device_id, user_id)
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    f"DELETE FROM cellar_bottles WHERE id = %s AND {where_owner}",
                    (bottle_id, *owner_params),
                )
                deleted = cur.rowcount > 0
            con.commit()
        return deleted

    def delete_device_data(self, device_id: str) -> None:
        """Deletes guest-only rows for device_id (never touches claimed account rows)."""
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute("DELETE FROM scan_history WHERE device_id = %s AND user_id IS NULL", (device_id,))
                cur.execute("DELETE FROM cellar_bottles WHERE device_id = %s AND user_id IS NULL", (device_id,))
                cur.execute("DELETE FROM journal_entries WHERE device_id = %s AND user_id IS NULL", (device_id,))
            con.commit()

    def reserve_daily_scan(self, limit: Optional[int] = None, day_str: Optional[str] = None) -> bool:
        daily_limit = limit if limit is not None else int(os.getenv("DAILY_SCAN_LIMIT", "300"))
        day = day_str or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO usage (day, scans) VALUES (%s, 1)
                    ON CONFLICT (day) DO UPDATE SET scans = usage.scans + 1
                    WHERE usage.scans < %s
                    """,
                    (day, daily_limit),
                )
                ok = cur.rowcount == 1
            con.commit()
        return ok

    # -------------------------------------------------------------
    # Scan Cost & Telemetry Events (§2.6 / §4.2)
    # -------------------------------------------------------------
    def record_scan_event(
        self,
        principal_key: str,
        *,
        kind: str = "scan",
        model: Optional[str] = None,
        photos: int = 1,
        prompt_tokens: int = 0,
        output_tokens: int = 0,
        latency_ms: float = 0.0,
        cost_usd: float = 0.0,
        tier: Optional[str] = None,
        charged: bool = True,
        refunded: bool = False,
        idempotency_key: Optional[str] = None,
        refine_of: Optional[str] = None,
        escalated: bool = False,
    ) -> str:
        event_id = f"evt_{uuid.uuid4().hex[:14]}"
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO scan_events (
                        id, principal_key, kind, model, photos,
                        prompt_tokens, output_tokens, latency_ms, cost_usd,
                        tier, charged, refunded, idempotency_key, refine_of, escalated
                    ) VALUES (
                        %s, %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s
                    )
                    """,
                    (
                        event_id,
                        principal_key,
                        kind,
                        model,
                        int(photos),
                        int(prompt_tokens),
                        int(output_tokens),
                        float(latency_ms),
                        float(cost_usd),
                        tier,
                        bool(charged),
                        bool(refunded),
                        idempotency_key,
                        refine_of,
                        bool(escalated),
                    ),
                )
            con.commit()
        return event_id

    def get_scan_events_summary(self, days: int = 30) -> List[Dict[str, Any]]:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        TO_CHAR(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD') AS day,
                        COALESCE(model, 'unknown') AS model,
                        COUNT(*) AS scans,
                        SUM(CASE WHEN tier = 'unidentified' THEN 1 ELSE 0 END) AS unidentified_scans,
                        SUM(CASE WHEN escalated THEN 1 ELSE 0 END) AS escalated_scans,
                        COALESCE(SUM(prompt_tokens), 0) AS total_prompt_tokens,
                        COALESCE(SUM(output_tokens), 0) AS total_output_tokens,
                        ROUND(COALESCE(AVG(latency_ms), 0)::numeric, 1) AS avg_latency_ms,
                        ROUND(COALESCE(SUM(cost_usd), 0)::numeric, 6) AS total_cost_usd
                    FROM scan_events
                    WHERE created_at >= NOW() - (%s || ' days')::interval
                    GROUP BY 1, 2
                    ORDER BY 1 DESC, 3 DESC
                    """,
                    (int(days),),
                )
                return [dict(r) for r in cur.fetchall()]

    # -------------------------------------------------------------
    # Phase 2: Entitlements, Billing Events, Atomic Quotas & Idempotency
    # -------------------------------------------------------------
    def _hydrate_entitlement(self, row: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not row:
            return None
        d = dict(row)
        for col in ("purchased_at", "expires_at", "grace_until", "last_event_at", "updated_at"):
            d[col] = self._iso(d.get(col))
        return d

    def get_entitlement(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute("SELECT * FROM entitlements WHERE user_id = %s", (user_id,))
                row = cur.fetchone()
        return self._hydrate_entitlement(row)

    def upsert_entitlement(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO entitlements (
                        user_id, plan, status, product_id, period_type, store, environment,
                        original_txn_id, purchased_at, expires_at, grace_until, will_renew,
                        last_event_id, last_event_at, updated_at
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s,
                        %s, %s, NOW()
                    )
                    ON CONFLICT (user_id) DO UPDATE SET
                        plan = EXCLUDED.plan,
                        status = EXCLUDED.status,
                        product_id = COALESCE(EXCLUDED.product_id, entitlements.product_id),
                        period_type = COALESCE(EXCLUDED.period_type, entitlements.period_type),
                        store = COALESCE(EXCLUDED.store, entitlements.store),
                        environment = COALESCE(EXCLUDED.environment, entitlements.environment),
                        original_txn_id = COALESCE(EXCLUDED.original_txn_id, entitlements.original_txn_id),
                        purchased_at = COALESCE(EXCLUDED.purchased_at, entitlements.purchased_at),
                        expires_at = EXCLUDED.expires_at,
                        grace_until = EXCLUDED.grace_until,
                        will_renew = EXCLUDED.will_renew,
                        last_event_id = COALESCE(EXCLUDED.last_event_id, entitlements.last_event_id),
                        last_event_at = COALESCE(EXCLUDED.last_event_at, entitlements.last_event_at),
                        updated_at = NOW()
                    RETURNING *
                    """,
                    (
                        user_id,
                        data.get("plan", "free"),
                        data.get("status", "expired"),
                        data.get("product_id"),
                        data.get("period_type"),
                        data.get("store"),
                        data.get("environment"),
                        data.get("original_txn_id"),
                        data.get("purchased_at"),
                        data.get("expires_at"),
                        data.get("grace_until"),
                        bool(data.get("will_renew", False)),
                        data.get("last_event_id"),
                        data.get("last_event_at"),
                    ),
                )
                row = cur.fetchone()
            con.commit()
        return self._hydrate_entitlement(row) or {}

    def record_billing_event(
        self,
        event_id: str,
        user_id: Optional[str],
        event_type: str,
        environment: Optional[str],
        payload: Dict[str, Any],
    ) -> bool:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO billing_events (event_id, user_id, type, environment, payload)
                    VALUES (%s, %s, %s, %s, %s::jsonb)
                    ON CONFLICT (event_id) DO NOTHING
                    """,
                    (event_id, user_id, event_type, environment, json.dumps(payload)),
                )
                inserted = cur.rowcount == 1
            con.commit()
        return inserted

    def mark_billing_event_processed(self, event_id: str, error: Optional[str] = None) -> None:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    "UPDATE billing_events SET processed_at = NOW(), error = %s WHERE event_id = %s",
                    (error, event_id),
                )
            con.commit()

    def atomic_increment_usage(
        self,
        principal_key: str,
        kind: str,
        period_key: str,
        limit: int,
    ) -> Optional[int]:
        if limit <= 0:
            return None
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO usage_counters (principal_key, kind, period_key, used, updated_at)
                    VALUES (%s, %s, %s, 1, NOW())
                    ON CONFLICT (principal_key, kind, period_key) DO UPDATE
                        SET used = usage_counters.used + 1, updated_at = NOW()
                    WHERE usage_counters.used < %s
                    RETURNING used
                    """,
                    (principal_key, kind, period_key, int(limit)),
                )
                row = cur.fetchone()
            con.commit()
        return int(row["used"]) if row else None

    def decrement_usage(self, principal_key: str, kind: str, period_key: str) -> int:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    UPDATE usage_counters
                    SET used = GREATEST(0, used - 1), updated_at = NOW()
                    WHERE principal_key = %s AND kind = %s AND period_key = %s
                    RETURNING used
                    """,
                    (principal_key, kind, period_key),
                )
                row = cur.fetchone()
            con.commit()
        return int(row["used"]) if row else 0

    def get_usage_count(self, principal_key: str, kind: str, period_key: str) -> int:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    "SELECT used FROM usage_counters WHERE principal_key = %s AND kind = %s AND period_key = %s",
                    (principal_key, kind, period_key),
                )
                row = cur.fetchone()
        return int(row["used"]) if row else 0

    def reset_usage_counter(
        self,
        principal_key: str,
        kind: str,
        period_key: Optional[str] = None,
    ) -> int:
        with self._connect() as con:
            with con.cursor() as cur:
                if period_key:
                    cur.execute(
                        "DELETE FROM usage_counters WHERE principal_key = %s AND kind = %s AND period_key = %s",
                        (principal_key, kind, period_key),
                    )
                else:
                    cur.execute(
                        "DELETE FROM usage_counters WHERE principal_key = %s AND kind = %s",
                        (principal_key, kind),
                    )
                removed = cur.rowcount
            con.commit()
        return removed

    def count_unidentified_refunds_today(self, principal_key: str, day_str: str) -> int:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    SELECT COUNT(*) AS cnt FROM scan_events
                    WHERE principal_key = %s
                      AND refunded = TRUE
                      AND tier = 'unidentified'
                      AND TO_CHAR(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD') = %s
                    """,
                    (principal_key, day_str),
                )
                return int(cur.fetchone()["cnt"])

    def get_today_spend_usd(self, day_str: str) -> float:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    SELECT COALESCE(SUM(cost_usd), 0) AS total
                    FROM scan_events
                    WHERE TO_CHAR(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD') = %s
                    """,
                    (day_str,),
                )
                return float(cur.fetchone()["total"] or 0.0)

    def get_idempotent_response(
        self,
        principal_key: str,
        idem_key: str,
        ttl_minutes: int = 10,
    ) -> Optional[Dict[str, Any]]:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    SELECT response_json FROM idempotency_keys
                    WHERE principal_key = %s
                      AND idem_key = %s
                      AND created_at >= NOW() - (%s || ' minutes')::interval
                    """,
                    (principal_key, idem_key, int(ttl_minutes)),
                )
                row = cur.fetchone()
        if not row:
            return None
        val = row["response_json"]
        return val if isinstance(val, dict) else json.loads(val)

    def save_idempotent_response(
        self,
        principal_key: str,
        idem_key: str,
        scan_id: Optional[str],
        response_dict: Dict[str, Any],
    ) -> None:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO idempotency_keys (principal_key, idem_key, scan_id, response_json, created_at)
                    VALUES (%s, %s, %s, %s::jsonb, NOW())
                    ON CONFLICT (principal_key, idem_key) DO UPDATE SET
                        scan_id = EXCLUDED.scan_id,
                        response_json = EXCLUDED.response_json,
                        created_at = NOW()
                    """,
                    (principal_key, idem_key, scan_id, json.dumps(response_dict)),
                )
            con.commit()

    def is_scan_refinable(
        self,
        scan_id: str,
        principal_key: str,
        device_id: Optional[str],
        user_id: Optional[str],
        max_age_minutes: int = 15,
    ) -> bool:
        where_owner, owner_params = _pg_owner_clause(device_id, user_id)
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT id FROM scan_history
                    WHERE id = %s AND {where_owner}
                      AND created_at >= NOW() - (%s || ' minutes')::interval
                    """,
                    (scan_id, *owner_params, int(max_age_minutes)),
                )
                if not cur.fetchone():
                    return False
                cur.execute(
                    "SELECT 1 FROM scan_events WHERE principal_key = %s AND refine_of = %s LIMIT 1",
                    (principal_key, scan_id),
                )
                return cur.fetchone() is None
