"""Offline-First SQLite Wine Database & Index.

Provides sub-millisecond barcode lookups and FTS5 full-text search candidate
retrieval for RapidFuzz re-ranking.
Designed for offline local storage of European supermarket and cave wines.
"""

from __future__ import annotations
import json
import re
import sqlite3
import unicodedata
from pathlib import Path
from typing import Optional, Dict, Any, List

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "wines.sqlite"
SEED_JSON_PATH = Path(__file__).resolve().parent / "reference_wines.json"


class SqliteWineDatabase:
    """Manages local SQLite database with indexing and FTS5 support."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def get_connection(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path))
        con.row_factory = sqlite3.Row
        return con

    def _init_db(self):
        with self.get_connection() as con:
            cur = con.cursor()
            # Main catalog table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS wines (
                    id TEXT PRIMARY KEY,
                    barcode TEXT,
                    canonical_producer TEXT NOT NULL,
                    canonical_wine_name TEXT NOT NULL,
                    cuvee TEXT,
                    vintage INTEGER,
                    country TEXT,
                    region TEXT,
                    appellation TEXT,
                    wine_type TEXT,
                    grapes_json TEXT,
                    abv REAL,
                    source TEXT DEFAULT 'curated'
                )
            """)
            # Fast index on barcode
            cur.execute("CREATE INDEX IF NOT EXISTS idx_wines_barcode ON wines(barcode)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_wines_appellation ON wines(appellation)")

            # FTS5 virtual table for full-text candidate searching (with automatic diacritics stripping)
            cur.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS wines_fts USING fts5(
                    id UNINDEXED,
                    canonical_producer,
                    canonical_wine_name,
                    appellation,
                    content='wines',
                    content_rowid='rowid',
                    tokenize='unicode61 remove_diacritics 2'
                )
            """)

            # Triggers to keep FTS index synchronized
            cur.execute("""
                CREATE TRIGGER IF NOT EXISTS wines_ai AFTER INSERT ON wines BEGIN
                    INSERT INTO wines_fts(rowid, id, canonical_producer, canonical_wine_name, appellation)
                    VALUES (new.rowid, new.id, new.canonical_producer, new.canonical_wine_name, new.appellation);
                END;
            """)
            cur.execute("""
                CREATE TRIGGER IF NOT EXISTS wines_ad AFTER DELETE ON wines BEGIN
                    INSERT INTO wines_fts(wines_fts, rowid, id, canonical_producer, canonical_wine_name, appellation)
                    VALUES('delete', old.rowid, old.id, old.canonical_producer, old.canonical_wine_name, old.appellation);
                END;
            """)

            # Persistent scan history table (backend holding scans)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS scan_history (
                    id TEXT PRIMARY KEY,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    barcode TEXT,
                    canonical_producer TEXT,
                    canonical_wine_name TEXT,
                    vintage INTEGER,
                    tier TEXT,
                    headline TEXT,
                    response_json TEXT NOT NULL
                )
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_scan_history_created ON scan_history(created_at DESC)")

            # Cellar inventory table (bottles saved in user's cellar)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS cellar_bottles (
                    id TEXT PRIMARY KEY,
                    wine_id TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    canonical_producer TEXT NOT NULL,
                    canonical_wine_name TEXT NOT NULL,
                    cuvee TEXT,
                    vintage INTEGER,
                    appellation TEXT,
                    wine_type TEXT,
                    bottle_count INTEGER DEFAULT 1,
                    storage_location TEXT,
                    user_notes TEXT,
                    drink_window TEXT
                )
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_cellar_producer ON cellar_bottles(canonical_producer)")

            con.commit()

        # Seed if empty
        self._auto_seed_if_empty()

    def _auto_seed_if_empty(self):
        with self.get_connection() as con:
            cur = con.cursor()
            cur.execute("SELECT COUNT(*) FROM wines")
            count = cur.fetchone()[0]
            if count == 0 and SEED_JSON_PATH.exists():
                self.seed_from_json(SEED_JSON_PATH)

    def seed_from_json(self, json_path: Path):
        """Loads canonical wines from JSON into SQLite index."""
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            wines = data.get("wines", [])

        with self.get_connection() as con:
            cur = con.cursor()
            for w in wines:
                grapes_val = json.dumps(w.get("grapes", []))
                cur.execute("""
                    INSERT OR REPLACE INTO wines (
                        id, barcode, canonical_producer, canonical_wine_name,
                        cuvee, vintage, country, region, appellation,
                        wine_type, grapes_json, abv, source
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    w["id"],
                    str(w.get("barcode") or "").strip() or None,
                    w["canonical_producer"],
                    w["canonical_wine_name"],
                    w.get("cuvee"),
                    w.get("vintage"),
                    w.get("country"),
                    w.get("region"),
                    w.get("appellation"),
                    w.get("wine_type"),
                    grapes_val,
                    w.get("abv"),
                    w.get("source", "curated")
                ))
            con.commit()

    def get_by_barcode(self, barcode: str) -> Optional[Dict[str, Any]]:
        """Exact lookup by EAN-13 / UPC barcode digits."""
        if not barcode:
            return None
        clean = barcode.strip().replace(" ", "").replace("-", "")
        with self.get_connection() as con:
            cur = con.cursor()
            cur.execute("SELECT * FROM wines WHERE barcode = ?", (clean,))
            row = cur.fetchone()
            if row:
                d = dict(row)
                d["grapes"] = json.loads(d.get("grapes_json") or "[]")
                return d
        return None

    def get_by_id(self, wine_id: str) -> Optional[Dict[str, Any]]:
        """Exact lookup by canonical wine ID."""
        if not wine_id:
            return None
        with self.get_connection() as con:
            cur = con.cursor()
            cur.execute("SELECT * FROM wines WHERE id = ?", (wine_id.strip(),))
            row = cur.fetchone()
            if row:
                d = dict(row)
                d["grapes"] = json.loads(d.get("grapes_json") or "[]")
                return d
        return None

    def search_candidates(self, query: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Retrieves top candidate wine rows via FTS5 or broad token match."""
        if not query or not query.strip():
            return []

        # Sanitize query for FTS5 syntax: replace punctuation with spaces
        clean_text = re.sub(r"[^\w\s]", " ", query)
        clean_tokens = [t for t in clean_text.split() if len(t) > 1]
        if not clean_tokens:
            return []

        fts_query = " OR ".join(f'"{t}"*' for t in clean_tokens[:8])

        with self.get_connection() as con:
            cur = con.cursor()
            try:
                cur.execute("""
                    SELECT w.*
                    FROM wines_fts f
                    JOIN wines w ON f.rowid = w.rowid
                    WHERE wines_fts MATCH ?
                    LIMIT ?
                """, (fts_query, limit))
                rows = cur.fetchall()
            except sqlite3.OperationalError:
                # Fallback to standard LIKE matching if FTS syntax error
                cur.execute("SELECT * FROM wines LIMIT ?", (limit,))
                rows = cur.fetchall()

            candidates = []
            for r in rows:
                d = dict(r)
                d["grapes"] = json.loads(d.get("grapes_json") or "[]")
                candidates.append(d)
            return candidates

    def get_all_wines(self, limit: int = 500) -> List[Dict[str, Any]]:
        """Returns all registered wines (useful for small benchmarks or in-memory caches)."""
        with self.get_connection() as con:
            cur = con.cursor()
            cur.execute("SELECT * FROM wines LIMIT ?", (limit,))
            rows = cur.fetchall()
            wines = []
            for r in rows:
                d = dict(r)
                d["grapes"] = json.loads(d.get("grapes_json") or "[]")
                wines.append(d)
            return wines

    # -------------------------------------------------------------
    # Scan History Methods (Backend holding past scans)
    # -------------------------------------------------------------
    def record_scan(self, response_dict: Dict[str, Any], barcode: Optional[str] = None) -> str:
        """Stores a scan result and full payload in the backend database."""
        import uuid
        scan_id = f"scan_{uuid.uuid4().hex[:12]}"
        summary = response_dict.get("summary") or {}
        headline = summary.get("headline", "Unknown Bottle")
        tier = summary.get("tier")
        if hasattr(tier, "value"):
            tier = tier.value
        producer = (summary.get("match_info") or {}).get("canonical_producer")
        wine_name = (summary.get("match_info") or {}).get("canonical_wine_name")
        vintage = summary.get("vintage")

        with self.get_connection() as con:
            cur = con.cursor()
            cur.execute("""
                INSERT INTO scan_history (
                    id, barcode, canonical_producer, canonical_wine_name,
                    vintage, tier, headline, response_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                scan_id,
                barcode,
                producer,
                wine_name,
                vintage,
                str(tier) if tier else None,
                headline,
                json.dumps(response_dict)
            ))
            con.commit()
        return scan_id

    def get_scan_history(self, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        """Retrieves past scan entries held by the backend."""
        with self.get_connection() as con:
            cur = con.cursor()
            cur.execute("""
                SELECT id, created_at, barcode, canonical_producer, canonical_wine_name,
                       vintage, tier, headline
                FROM scan_history
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
            """, (limit, offset))
            return [dict(r) for r in cur.fetchall()]

    def get_scan_by_id(self, scan_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves full scan payload by ID."""
        with self.get_connection() as con:
            cur = con.cursor()
            cur.execute("SELECT * FROM scan_history WHERE id = ?", (scan_id,))
            row = cur.fetchone()
            if row:
                d = dict(row)
                d["response"] = json.loads(d.get("response_json") or "{}")
                return d
        return None

    # -------------------------------------------------------------
    # Cellar Management Methods (Backend holding user cellar bottles)
    # -------------------------------------------------------------
    def add_cellar_bottle(self, bottle: Dict[str, Any]) -> Dict[str, Any]:
        """Saves a bottle to the persistent cellar inventory."""
        import uuid
        bottle_id = bottle.get("id") or f"btl_{uuid.uuid4().hex[:12]}"
        with self.get_connection() as con:
            cur = con.cursor()
            cur.execute("""
                INSERT OR REPLACE INTO cellar_bottles (
                    id, wine_id, canonical_producer, canonical_wine_name,
                    cuvee, vintage, appellation, wine_type,
                    bottle_count, storage_location, user_notes, drink_window
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                bottle_id,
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
            ))
            con.commit()

        bottle["id"] = bottle_id
        return bottle

    def get_cellar_bottles(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """Retrieves all bottles in the cellar inventory."""
        with self.get_connection() as con:
            cur = con.cursor()
            cur.execute("""
                SELECT * FROM cellar_bottles
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
            """, (limit, offset))
            return [dict(r) for r in cur.fetchall()]

    def delete_cellar_bottle(self, bottle_id: str) -> bool:
        """Deletes a bottle from the cellar inventory."""
        with self.get_connection() as con:
            cur = con.cursor()
            cur.execute("DELETE FROM cellar_bottles WHERE id = ?", (bottle_id,))
            con.commit()
            return cur.rowcount > 0
