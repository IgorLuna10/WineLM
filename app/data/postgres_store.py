"""PostgreSQL (Supabase) User Data Store (P0-04).

Activated automatically when DATABASE_URL starts with postgres:// or postgresql://.
Replaces ephemeral local userdata.sqlite while keeping read-only wines.sqlite bundled.
"""

from __future__ import annotations
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Dict, Any, List

from app.pipeline.drink_window import derive_drink_status


class PostgresUserStore:
    """Persistent PostgreSQL/Supabase store for scan_history, cellar_bottles, journal_entries, and usage."""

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
        d["drink_status"] = derive_drink_status(
            d.get("drink_from_year"),
            d.get("drink_to_year"),
            d.get("peak_year"),
        )
        return d

    # -------------------------------------------------------------
    # Scan History
    # -------------------------------------------------------------
    def record_scan(
        self,
        response_dict: Dict[str, Any],
        barcode: Optional[str] = None,
        device_id: str = "legacy",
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
                        id, device_id, barcode, canonical_producer, canonical_wine_name,
                        vintage, tier, headline, response_json
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                    """,
                    (
                        scan_id,
                        device_id,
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

    def get_scan_history(self, device_id: str, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, device_id, created_at, barcode, canonical_producer,
                           canonical_wine_name, vintage, tier, headline
                    FROM scan_history
                    WHERE device_id = %s
                    ORDER BY created_at DESC
                    LIMIT %s OFFSET %s
                    """,
                    (device_id, limit, offset),
                )
                rows = cur.fetchall()
        for r in rows:
            r["created_at"] = self._iso(r.get("created_at"))
        return rows

    def get_scan_by_id(self, scan_id: str, device_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    "SELECT * FROM scan_history WHERE id = %s AND device_id = %s",
                    (scan_id, device_id),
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
    def add_cellar_bottle(self, bottle: Dict[str, Any], device_id: str = "legacy") -> Dict[str, Any]:
        bottle_id = bottle.get("id") or f"btl_{uuid.uuid4().hex[:12]}"
        tags = [str(t).strip()[:40] for t in (bottle.get("tags") or []) if str(t).strip()][:15]
        status = bottle.get("status") or "in_cellar"
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO cellar_bottles (
                        id, device_id, wine_id, updated_at, canonical_producer, canonical_wine_name,
                        cuvee, vintage, appellation, wine_type, bottle_count, storage_location,
                        user_notes, drink_window, drink_from_year, drink_to_year, peak_year,
                        status, tags_json
                    ) VALUES (
                        %s, %s, %s, NOW(), %s, %s,
                        %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s,
                        %s, %s::jsonb
                    )
                    ON CONFLICT (id) DO UPDATE SET
                        updated_at = NOW(),
                        bottle_count = EXCLUDED.bottle_count,
                        storage_location = EXCLUDED.storage_location,
                        user_notes = EXCLUDED.user_notes,
                        status = EXCLUDED.status,
                        tags_json = EXCLUDED.tags_json
                    RETURNING *
                    """,
                    (
                        bottle_id,
                        device_id,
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
                    ),
                )
                saved = cur.fetchone()
            con.commit()
        return self._hydrate_cellar_row(saved)

    def get_cellar_bottles(
        self,
        device_id: str,
        limit: int = 100,
        offset: int = 0,
        status: Optional[str] = None,
        drink_status: Optional[str] = None,
        q: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        clauses = ["device_id = %s"]
        params: List[Any] = [device_id]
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
        device_id: str,
        updates: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        allowed = {
            "bottle_count", "storage_location", "user_notes", "drink_window",
            "drink_from_year", "drink_to_year", "peak_year", "status", "tags",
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
            else:
                set_parts.append(f"{k} = %s")
                values.append(v)

        with self._connect() as con:
            with con.cursor() as cur:
                if not set_parts:
                    cur.execute(
                        "SELECT * FROM cellar_bottles WHERE id = %s AND device_id = %s",
                        (bottle_id, device_id),
                    )
                    row = cur.fetchone()
                    return self._hydrate_cellar_row(row) if row else None

                set_parts.append("updated_at = NOW()")
                values.extend([bottle_id, device_id])
                cur.execute(
                    f"UPDATE cellar_bottles SET {', '.join(set_parts)} WHERE id = %s AND device_id = %s RETURNING *",
                    tuple(values),
                )
                row = cur.fetchone()
            con.commit()
        return self._hydrate_cellar_row(row) if row else None

    def consume_cellar_bottle(
        self,
        bottle_id: str,
        device_id: str,
        quantity: int = 1,
        note: Optional[str] = None,
        occasion: Optional[str] = None,
        rating_private: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    "SELECT * FROM cellar_bottles WHERE id = %s AND device_id = %s FOR UPDATE",
                    (bottle_id, device_id),
                )
                row = cur.fetchone()
                if not row:
                    return None

                current_qty = int(row["bottle_count"] or 0)
                new_qty = max(0, current_qty - max(1, int(quantity)))
                new_status = "consumed" if new_qty == 0 else (row["status"] or "in_cellar")

                cur.execute(
                    "UPDATE cellar_bottles SET bottle_count = %s, status = %s, updated_at = NOW() "
                    "WHERE id = %s AND device_id = %s RETURNING *",
                    (new_qty, new_status, bottle_id, device_id),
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
                            id, device_id, bottle_id, wine_headline, vintage,
                            occasion, rating_private, note
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING *
                        """,
                        (
                            entry_id,
                            device_id,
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

    def get_cellar_stats(self, device_id: str) -> Dict[str, Any]:
        bottles = self.get_cellar_bottles(device_id=device_id, limit=500)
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

    def get_journal_entries(self, device_id: str, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    "SELECT * FROM journal_entries WHERE device_id = %s ORDER BY consumed_at DESC LIMIT %s OFFSET %s",
                    (device_id, limit, offset),
                )
                rows = cur.fetchall()
        for r in rows:
            r["consumed_at"] = self._iso(r.get("consumed_at"))
            r["created_at"] = self._iso(r.get("created_at"))
        return rows

    def delete_journal_entry(self, entry_id: str, device_id: str) -> bool:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute("DELETE FROM journal_entries WHERE id = %s AND device_id = %s", (entry_id, device_id))
                deleted = cur.rowcount > 0
            con.commit()
        return deleted

    def count_cellar_bottles(self, device_id: str) -> int:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute("SELECT COUNT(*) AS cnt FROM cellar_bottles WHERE device_id = %s", (device_id,))
                return int(cur.fetchone()["cnt"])

    def delete_cellar_bottle(self, bottle_id: str, device_id: str) -> bool:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute("DELETE FROM cellar_bottles WHERE id = %s AND device_id = %s", (bottle_id, device_id))
                deleted = cur.rowcount > 0
            con.commit()
        return deleted

    def delete_device_data(self, device_id: str) -> None:
        with self._connect() as con:
            with con.cursor() as cur:
                cur.execute("DELETE FROM scan_history WHERE device_id = %s", (device_id,))
                cur.execute("DELETE FROM cellar_bottles WHERE device_id = %s", (device_id,))
                cur.execute("DELETE FROM journal_entries WHERE device_id = %s", (device_id,))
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
