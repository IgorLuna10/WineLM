"""Offline-First SQLite Wine Database & Index.

Provides sub-millisecond barcode lookups and FTS5 full-text search candidate
retrieval for RapidFuzz re-ranking.
Splits read-only canonical catalog (wines.sqlite) from writable user data (userdata.sqlite).
"""

from __future__ import annotations
import json
import os
import re
import sqlite3
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
from app.pipeline.drink_window import derive_drink_status
from app.data.postgres_store import DeviceAlreadyClaimedError, RevisionConflictError

DEFAULT_CATALOG_DB_PATH = Path(__file__).resolve().parent / "wines.sqlite"
DEFAULT_USER_DB_PATH = Path(__file__).resolve().parent / "userdata.sqlite"
SEED_JSON_PATH = Path(__file__).resolve().parent / "reference_wines.json"


def _sqlite_owner_clause(device_id: Optional[str], user_id: Optional[str]) -> Tuple[str, List[Any]]:
    if user_id:
        return "user_id = ?", [user_id]
    return "device_id = ? AND user_id IS NULL", [device_id or "legacy"]


class SqliteWineDatabase:
    """Manages local SQLite database with indexing, FTS5 support, and device-scoped user data."""

    def __init__(
        self,
        catalog_db_path: Optional[Path] = None,
        user_db_path: Optional[Path] = None,
    ):
        cat_env = os.getenv("CATALOG_DB_PATH")
        usr_env = os.getenv("USER_DB_PATH")
        self.catalog_db_path = catalog_db_path or (Path(cat_env) if cat_env else DEFAULT_CATALOG_DB_PATH)
        
        target_user_path = user_db_path or (Path(usr_env) if usr_env else DEFAULT_USER_DB_PATH)
        try:
            target_user_path.parent.mkdir(parents=True, exist_ok=True)
            test_file = target_user_path.parent / ".perm_check"
            test_file.touch()
            test_file.unlink()
            self.user_db_path = target_user_path
        except (OSError, PermissionError):
            self.user_db_path = DEFAULT_USER_DB_PATH
            self.user_db_path.parent.mkdir(parents=True, exist_ok=True)

        self.catalog_db_path.parent.mkdir(parents=True, exist_ok=True)

        self._init_catalog_db()

        pg_dsn = (os.getenv("DATABASE_URL") or "").strip()
        self._pg_store = None
        if pg_dsn.startswith(("postgres://", "postgresql://")) and user_db_path is None:
            from app.data.postgres_store import PostgresUserStore
            self._pg_store = PostgresUserStore(pg_dsn)
        else:
            self._init_user_db()

    def get_catalog_connection(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.catalog_db_path))
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA busy_timeout=5000;")
        return con

    # Alias for pipeline compatibility
    def get_connection(self) -> sqlite3.Connection:
        return self.get_catalog_connection()

    def get_user_connection(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.user_db_path))
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA busy_timeout=5000;")
        return con

    def _init_catalog_db(self):
        with self.get_catalog_connection() as con:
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
            # Fast index on barcode and appellation
            cur.execute("CREATE INDEX IF NOT EXISTS idx_wines_barcode ON wines(barcode)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_wines_appellation ON wines(appellation)")

            # FTS5 virtual table for full-text candidate searching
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
            con.commit()

        self._auto_seed_catalog_if_empty()

    def _init_user_db(self):
        with self.get_user_connection() as con:
            cur = con.cursor()
            # Authenticated user profiles (Phase 1)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS profiles (
                    id TEXT PRIMARY KEY,
                    email TEXT,
                    display_name TEXT,
                    locale TEXT NOT NULL DEFAULT 'en',
                    units TEXT NOT NULL DEFAULT 'metric',
                    onboarding_flags TEXT NOT NULL DEFAULT '{}',
                    apple_refresh_token_enc TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    deleted_at TIMESTAMP
                )
            """)

            # Registered devices & guest->account claim tracking
            cur.execute("""
                CREATE TABLE IF NOT EXISTS devices (
                    device_id TEXT PRIMARY KEY,
                    user_id TEXT,
                    claimed_by_user_id TEXT,
                    first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    app_version TEXT,
                    os_version TEXT,
                    attest_state TEXT
                )
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_devices_user_id ON devices(user_id)")

            # Persistent scan history table (scoped by user_id or guest device_id)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS scan_history (
                    id TEXT PRIMARY KEY,
                    device_id TEXT NOT NULL DEFAULT 'legacy',
                    user_id TEXT,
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
            cur.execute("CREATE INDEX IF NOT EXISTS idx_scan_device ON scan_history(device_id)")

            # Cellar inventory table (scoped by user_id or guest device_id)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS cellar_bottles (
                    id TEXT PRIMARY KEY,
                    device_id TEXT NOT NULL DEFAULT 'legacy',
                    user_id TEXT,
                    wine_id TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    canonical_producer TEXT NOT NULL,
                    canonical_wine_name TEXT NOT NULL,
                    cuvee TEXT,
                    vintage INTEGER,
                    appellation TEXT,
                    wine_type TEXT,
                    bottle_count INTEGER DEFAULT 1,
                    storage_location TEXT,
                    user_notes TEXT,
                    drink_window TEXT,
                    drink_from_year INTEGER,
                    drink_to_year INTEGER,
                    peak_year INTEGER,
                    status TEXT NOT NULL DEFAULT 'in_cellar',
                    tags_json TEXT DEFAULT '[]',
                    rev INTEGER NOT NULL DEFAULT 1,
                    profile_json TEXT,
                    purchase_price REAL,
                    purchase_currency TEXT,
                    purchase_date TEXT,
                    purchase_place TEXT,
                    rating REAL,
                    remind INTEGER NOT NULL DEFAULT 0,
                    photo_thumb_key TEXT,
                    photo_front_key TEXT,
                    photo_back_key TEXT
                )
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_cellar_producer ON cellar_bottles(canonical_producer)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_cellar_device ON cellar_bottles(device_id)")

            # Private tasting journal entries (scoped by user_id or guest device_id, never public/shared)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS journal_entries (
                    id TEXT PRIMARY KEY,
                    device_id TEXT NOT NULL,
                    user_id TEXT,
                    bottle_id TEXT,
                    wine_headline TEXT NOT NULL,
                    vintage INTEGER,
                    occasion TEXT,
                    rating_private INTEGER,
                    note TEXT,
                    consumed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_journal_device ON journal_entries(device_id, consumed_at DESC)")

            # Global daily scan usage table (rate-limit ceiling)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS usage (
                    day TEXT PRIMARY KEY,
                    scans INTEGER NOT NULL DEFAULT 0
                )
            """)

            # Per-scan cost, token, model, and escalation audit log (§2.6 / §4.2)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS scan_events (
                    id TEXT PRIMARY KEY,
                    principal_key TEXT NOT NULL,
                    kind TEXT NOT NULL DEFAULT 'scan',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    model TEXT,
                    photos INTEGER NOT NULL DEFAULT 1,
                    prompt_tokens INTEGER NOT NULL DEFAULT 0,
                    output_tokens INTEGER NOT NULL DEFAULT 0,
                    latency_ms REAL NOT NULL DEFAULT 0,
                    cost_usd REAL NOT NULL DEFAULT 0,
                    tier TEXT,
                    charged INTEGER NOT NULL DEFAULT 1,
                    refunded INTEGER NOT NULL DEFAULT 0,
                    idempotency_key TEXT,
                    refine_of TEXT,
                    escalated INTEGER NOT NULL DEFAULT 0
                )
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_scan_events_created ON scan_events(created_at DESC)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_scan_events_principal ON scan_events(principal_key, created_at DESC)")

            # Phase 2: Entitlements, Billing Events, Atomic Usage Counters & Idempotency
            cur.execute("""
                CREATE TABLE IF NOT EXISTS entitlements (
                    user_id TEXT PRIMARY KEY,
                    plan TEXT NOT NULL DEFAULT 'free',
                    status TEXT NOT NULL DEFAULT 'expired',
                    product_id TEXT,
                    period_type TEXT,
                    store TEXT,
                    environment TEXT,
                    original_txn_id TEXT,
                    purchased_at TIMESTAMP,
                    expires_at TIMESTAMP,
                    grace_until TIMESTAMP,
                    will_renew INTEGER NOT NULL DEFAULT 0,
                    last_event_id TEXT,
                    last_event_at TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS billing_events (
                    event_id TEXT PRIMARY KEY,
                    user_id TEXT,
                    type TEXT NOT NULL,
                    environment TEXT,
                    payload TEXT NOT NULL,
                    received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    processed_at TIMESTAMP,
                    error TEXT
                )
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_billing_events_user ON billing_events(user_id, received_at DESC)")
            cur.execute("""
                CREATE TABLE IF NOT EXISTS usage_counters (
                    principal_key TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    period_key TEXT NOT NULL,
                    used INTEGER NOT NULL DEFAULT 0,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (principal_key, kind, period_key)
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS idempotency_keys (
                    principal_key TEXT NOT NULL,
                    idem_key TEXT NOT NULL,
                    scan_id TEXT,
                    response_json TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (principal_key, idem_key)
                )
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_idempotency_created ON idempotency_keys(created_at DESC)")
            con.commit()

        self._migrate_user_db()

    def _migrate_user_db(self):
        """Ensures device_id, user_id, and v2 columns/indices exist in user tables."""
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute("PRAGMA table_info(scan_history)")
            cols = [row["name"] for row in cur.fetchall()]
            if cols and "device_id" not in cols:
                cur.execute("ALTER TABLE scan_history ADD COLUMN device_id TEXT NOT NULL DEFAULT 'legacy'")
                cur.execute("CREATE INDEX IF NOT EXISTS idx_scan_device ON scan_history(device_id)")
            if cols and "user_id" not in cols:
                cur.execute("ALTER TABLE scan_history ADD COLUMN user_id TEXT")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_scan_user ON scan_history(user_id, created_at DESC)")

            cur.execute("PRAGMA table_info(cellar_bottles)")
            cols = [row["name"] for row in cur.fetchall()]
            if cols and "device_id" not in cols:
                cur.execute("ALTER TABLE cellar_bottles ADD COLUMN device_id TEXT NOT NULL DEFAULT 'legacy'")
                cur.execute("CREATE INDEX IF NOT EXISTS idx_cellar_device ON cellar_bottles(device_id)")
            if cols and "user_id" not in cols:
                cur.execute("ALTER TABLE cellar_bottles ADD COLUMN user_id TEXT")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_cellar_user ON cellar_bottles(user_id, created_at DESC)")
            cellar_v2_cols = {
                "updated_at": "TIMESTAMP",
                "drink_from_year": "INTEGER",
                "drink_to_year": "INTEGER",
                "peak_year": "INTEGER",
                "status": "TEXT NOT NULL DEFAULT 'in_cellar'",
                "tags_json": "TEXT DEFAULT '[]'",
                "rev": "INTEGER NOT NULL DEFAULT 1",
                "profile_json": "TEXT",
                "purchase_price": "REAL",
                "purchase_currency": "TEXT",
                "purchase_date": "TEXT",
                "purchase_place": "TEXT",
                "rating": "REAL",
                "remind": "INTEGER NOT NULL DEFAULT 0",
                "photo_thumb_key": "TEXT",
                "photo_front_key": "TEXT",
                "photo_back_key": "TEXT",
            }
            for col_name, col_def in cellar_v2_cols.items():
                if cols and col_name not in cols:
                    cur.execute(f"ALTER TABLE cellar_bottles ADD COLUMN {col_name} {col_def}")

            cur.execute("PRAGMA table_info(journal_entries)")
            jcols = [row["name"] for row in cur.fetchall()]
            if jcols and "user_id" not in jcols:
                cur.execute("ALTER TABLE journal_entries ADD COLUMN user_id TEXT")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_journal_user ON journal_entries(user_id, consumed_at DESC)")
            con.commit()

    def _auto_seed_catalog_if_empty(self):
        with self.get_catalog_connection() as con:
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

        with self.get_catalog_connection() as con:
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

    def rebuild_catalog(self, json_path: Optional[Path] = None) -> int:
        """Clears and re-seeds canonical wines from reference JSON into SQLite and FTS5 index."""
        target_json = json_path or SEED_JSON_PATH
        with self.get_catalog_connection() as con:
            cur = con.cursor()
            cur.execute("DELETE FROM wines")
            con.commit()
        self.seed_from_json(target_json)
        with self.get_catalog_connection() as con:
            cur = con.cursor()
            cur.execute("SELECT COUNT(*) FROM wines")
            return cur.fetchone()[0]

    def get_by_barcode(self, barcode: str) -> Optional[Dict[str, Any]]:
        """Exact lookup by EAN-13 / UPC barcode digits."""
        if not barcode:
            return None
        clean = barcode.strip().replace(" ", "").replace("-", "")
        with self.get_catalog_connection() as con:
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
        with self.get_catalog_connection() as con:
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

        clean_text = re.sub(r"[^\w\s]", " ", query)
        clean_tokens = [t for t in clean_text.split() if len(t) > 1]
        if not clean_tokens:
            return []

        fts_query = " OR ".join(f'"{t}"*' for t in clean_tokens[:8])

        with self.get_catalog_connection() as con:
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
                cur.execute("SELECT * FROM wines LIMIT ?", (limit,))
                rows = cur.fetchall()

            candidates = []
            for r in rows:
                d = dict(r)
                d["grapes"] = json.loads(d.get("grapes_json") or "[]")
                candidates.append(d)
            return candidates

    def get_all_wines(self, limit: int = 500) -> List[Dict[str, Any]]:
        """Returns all registered canonical wines."""
        with self.get_catalog_connection() as con:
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
    # Profiles, Devices & Guest -> Account Claim (Phase 1)
    # -------------------------------------------------------------
    @staticmethod
    def _hydrate_profile_row(row: sqlite3.Row | Dict[str, Any]) -> Dict[str, Any]:
        d = dict(row)
        raw_flags = d.get("onboarding_flags")
        if isinstance(raw_flags, str):
            try:
                d["onboarding_flags"] = json.loads(raw_flags)
            except Exception:
                d["onboarding_flags"] = {}
        elif raw_flags is None:
            d["onboarding_flags"] = {}
        return d

    def ensure_profile(self, user_id: str, email: Optional[str] = None) -> Dict[str, Any]:
        if self._pg_store is not None:
            return self._pg_store.ensure_profile(user_id, email=email)
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                """
                INSERT INTO profiles (id, email, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    email = COALESCE(excluded.email, profiles.email),
                    updated_at = excluded.updated_at
                """,
                (user_id, email, now_iso, now_iso),
            )
            con.commit()
            cur.execute("SELECT * FROM profiles WHERE id = ?", (user_id,))
            return self._hydrate_profile_row(cur.fetchone())

    def get_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        if self._pg_store is not None:
            return self._pg_store.get_profile(user_id)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute("SELECT * FROM profiles WHERE id = ? AND deleted_at IS NULL", (user_id,))
            row = cur.fetchone()
            return self._hydrate_profile_row(row) if row else None

    def update_profile(self, user_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if self._pg_store is not None:
            return self._pg_store.update_profile(user_id, updates)
        allowed = {"display_name", "locale", "units", "onboarding_flags"}
        set_parts: List[str] = []
        values: List[Any] = []
        for k, v in updates.items():
            if k not in allowed:
                continue
            if k == "onboarding_flags":
                set_parts.append("onboarding_flags = ?")
                values.append(json.dumps(v or {}))
            else:
                set_parts.append(f"{k} = ?")
                values.append(v)
        if not set_parts:
            return self.get_profile(user_id)
        set_parts.append("updated_at = ?")
        values.append(datetime.now(timezone.utc).isoformat())
        values.append(user_id)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                f"UPDATE profiles SET {', '.join(set_parts)} WHERE id = ? AND deleted_at IS NULL",
                tuple(values),
            )
            con.commit()
            cur.execute("SELECT * FROM profiles WHERE id = ? AND deleted_at IS NULL", (user_id,))
            row = cur.fetchone()
            return self._hydrate_profile_row(row) if row else None

    def set_apple_refresh_token(self, user_id: str, encrypted_token: str) -> None:
        if self._pg_store is not None:
            return self._pg_store.set_apple_refresh_token(user_id, encrypted_token)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                "UPDATE profiles SET apple_refresh_token_enc = ?, updated_at = ? WHERE id = ?",
                (encrypted_token, datetime.now(timezone.utc).isoformat(), user_id),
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
        if self._pg_store is not None:
            return self._pg_store.touch_device(
                device_id, user_id=user_id, app_version=app_version, os_version=os_version
            )
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                """
                INSERT INTO devices (device_id, user_id, first_seen, last_seen, app_version, os_version)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(device_id) DO UPDATE SET
                    user_id = COALESCE(excluded.user_id, devices.user_id),
                    last_seen = excluded.last_seen,
                    app_version = COALESCE(excluded.app_version, devices.app_version),
                    os_version = COALESCE(excluded.os_version, devices.os_version)
                """,
                (device_id, user_id, now_iso, now_iso, app_version, os_version),
            )
            con.commit()

    def claim_device_data(self, user_id: str, device_id: str) -> Dict[str, Any]:
        """Atomically claims guest rows for device_id into user_id. Idempotent; raises on cross-user conflict."""
        if self._pg_store is not None:
            return self._pg_store.claim_device_data(user_id, device_id)
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                "INSERT OR IGNORE INTO devices (device_id, user_id, first_seen, last_seen) VALUES (?, ?, ?, ?)",
                (device_id, user_id, now_iso, now_iso),
            )
            cur.execute("SELECT claimed_by_user_id FROM devices WHERE device_id = ?", (device_id,))
            row = cur.fetchone()
            claimed_by = row["claimed_by_user_id"] if row else None
            if claimed_by and claimed_by != user_id:
                raise DeviceAlreadyClaimedError("Device data was already claimed by another account.")

            already_claimed = claimed_by == user_id
            cur.execute(
                "UPDATE scan_history SET user_id = ? WHERE device_id = ? AND user_id IS NULL",
                (user_id, device_id),
            )
            moved_scans = cur.rowcount

            cur.execute(
                "UPDATE cellar_bottles SET user_id = ? WHERE device_id = ? AND user_id IS NULL",
                (user_id, device_id),
            )
            moved_cellar = cur.rowcount

            cur.execute(
                "UPDATE journal_entries SET user_id = ? WHERE device_id = ? AND user_id IS NULL",
                (user_id, device_id),
            )
            moved_journal = cur.rowcount

            cur.execute(
                "UPDATE devices SET user_id = ?, claimed_by_user_id = ?, last_seen = ? WHERE device_id = ?",
                (user_id, user_id, now_iso, device_id),
            )
            con.commit()

        return {
            "moved_scans": moved_scans,
            "moved_cellar": moved_cellar,
            "moved_journal": moved_journal,
            "already_claimed": already_claimed,
        }

    def export_user_data(self, user_id: str) -> Dict[str, Any]:
        """GDPR JSON export for an authenticated user (profile, scans, cellar, journal)."""
        if self._pg_store is not None:
            return self._pg_store.export_user_data(user_id)
        profile = self.get_profile(user_id)
        if profile:
            profile.pop("apple_refresh_token_enc", None)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute("SELECT * FROM scan_history WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
            scans = []
            for r in cur.fetchall():
                d = dict(r)
                d["response_json"] = json.loads(d.get("response_json") or "{}")
                scans.append(d)

            cur.execute("SELECT * FROM cellar_bottles WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
            cellar = [self._hydrate_cellar_row(r) for r in cur.fetchall()]

            cur.execute("SELECT * FROM journal_entries WHERE user_id = ? ORDER BY consumed_at DESC", (user_id,))
            journal = [dict(r) for r in cur.fetchall()]

        return {
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "profile": profile,
            "scan_history": scans,
            "cellar_bottles": cellar,
            "journal_entries": journal,
        }

    def delete_user_account_data(self, user_id: str) -> Optional[str]:
        """Deletes all rows owned by user_id and returns stored encrypted Apple refresh token (if any)."""
        if self._pg_store is not None:
            return self._pg_store.delete_user_account_data(user_id)
        encrypted_apple_token: Optional[str] = None
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute("SELECT apple_refresh_token_enc FROM profiles WHERE id = ?", (user_id,))
            row = cur.fetchone()
            if row:
                encrypted_apple_token = row["apple_refresh_token_enc"]

            cur.execute("DELETE FROM scan_history WHERE user_id = ?", (user_id,))
            cur.execute("DELETE FROM cellar_bottles WHERE user_id = ?", (user_id,))
            cur.execute("DELETE FROM journal_entries WHERE user_id = ?", (user_id,))
            cur.execute("DELETE FROM entitlements WHERE user_id = ?", (user_id,))
            cur.execute(
                "UPDATE devices SET user_id = NULL, claimed_by_user_id = NULL WHERE user_id = ? OR claimed_by_user_id = ?",
                (user_id, user_id),
            )
            cur.execute("DELETE FROM profiles WHERE id = ?", (user_id,))
            con.commit()
        return encrypted_apple_token

    # -------------------------------------------------------------
    # Scan History Methods (Owner-scoped by user_id or guest device_id)
    # -------------------------------------------------------------
    def record_scan(
        self,
        response_dict: Dict[str, Any],
        barcode: Optional[str] = None,
        device_id: str = "legacy",
        user_id: Optional[str] = None,
    ) -> str:
        """Stores a scan result and full payload in the user database."""
        if self._pg_store is not None:
            return self._pg_store.record_scan(response_dict, barcode=barcode, device_id=device_id, user_id=user_id)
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

        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute("""
                INSERT INTO scan_history (
                    id, device_id, user_id, barcode, canonical_producer, canonical_wine_name,
                    vintage, tier, headline, response_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                scan_id,
                device_id or "account",
                user_id,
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

    def get_scan_history(
        self,
        device_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        user_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieves past scan entries strictly scoped to owner."""
        if self._pg_store is not None:
            return self._pg_store.get_scan_history(device_id=device_id, limit=limit, offset=offset, user_id=user_id)
        where_owner, owner_params = _sqlite_owner_clause(device_id, user_id)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(f"""
                SELECT id, device_id, user_id, created_at, barcode, canonical_producer, canonical_wine_name,
                       vintage, tier, headline
                FROM scan_history
                WHERE {where_owner}
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
            """, (*owner_params, limit, offset))
            return [dict(r) for r in cur.fetchall()]

    def get_scan_by_id(
        self,
        scan_id: str,
        device_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Retrieves full scan payload strictly scoped to owner."""
        if self._pg_store is not None:
            return self._pg_store.get_scan_by_id(scan_id, device_id=device_id, user_id=user_id)
        where_owner, owner_params = _sqlite_owner_clause(device_id, user_id)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(f"SELECT * FROM scan_history WHERE id = ? AND {where_owner}", (scan_id, *owner_params))
            row = cur.fetchone()
            if row:
                d = dict(row)
                d["response"] = json.loads(d.get("response_json") or "{}")
                return d
        return None

    # -------------------------------------------------------------
    # Cellar 2.0 & Private Tasting Journal Methods (Owner-scoped)
    # -------------------------------------------------------------
    @staticmethod
    def _hydrate_cellar_row(row: sqlite3.Row | Dict[str, Any]) -> Dict[str, Any]:
        d = dict(row)
        raw_tags = d.pop("tags_json", None)
        if isinstance(d.get("tags"), list):
            tags = d["tags"]
        else:
            try:
                tags = json.loads(raw_tags or "[]")
                if not isinstance(tags, list):
                    tags = []
            except Exception:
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

    def add_cellar_bottle(
        self,
        bottle: Dict[str, Any],
        device_id: str = "legacy",
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Saves a bottle to the persistent cellar inventory for owner."""
        if self._pg_store is not None:
            return self._pg_store.add_cellar_bottle(bottle, device_id=device_id, user_id=user_id)
        import uuid
        bottle_id = bottle.get("id") or f"btl_{uuid.uuid4().hex[:12]}"
        now_iso = datetime.now(timezone.utc).isoformat()
        tags = [str(t).strip()[:40] for t in (bottle.get("tags") or []) if str(t).strip()][:15]
        status = bottle.get("status") or "in_cellar"
        where_owner, owner_params = _sqlite_owner_clause(device_id, user_id)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute("""
                INSERT OR REPLACE INTO cellar_bottles (
                    id, device_id, user_id, wine_id, updated_at, canonical_producer, canonical_wine_name,
                    cuvee, vintage, appellation, wine_type,
                    bottle_count, storage_location, user_notes, drink_window,
                    drink_from_year, drink_to_year, peak_year, status, tags_json,
                    rev, profile_json, purchase_price, purchase_currency,
                    purchase_date, purchase_place, rating, remind,
                    photo_thumb_key, photo_front_key, photo_back_key
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                bottle_id,
                device_id or "account",
                user_id,
                bottle.get("wine_id"),
                now_iso,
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
                1,
                json.dumps(bottle.get("profile_json")) if bottle.get("profile_json") is not None else None,
                bottle.get("purchase_price"),
                bottle.get("purchase_currency"),
                bottle.get("purchase_date"),
                bottle.get("purchase_place"),
                bottle.get("rating"),
                1 if bottle.get("remind") else 0,
                bottle.get("photo_thumb_key"),
                bottle.get("photo_front_key"),
                bottle.get("photo_back_key"),
            ))
            con.commit()
            cur.execute(f"SELECT * FROM cellar_bottles WHERE id = ? AND {where_owner}", (bottle_id, *owner_params))
            saved = cur.fetchone()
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
        """Retrieves bottles in the cellar inventory for owner with optional filters."""
        if self._pg_store is not None:
            return self._pg_store.get_cellar_bottles(
                device_id=device_id, limit=limit, offset=offset,
                status=status, drink_status=drink_status, q=q, user_id=user_id,
            )
        where_owner, params = _sqlite_owner_clause(device_id, user_id)
        clauses = [where_owner]
        if status and status != "all":
            clauses.append("status = ?")
            params.append(status)
        if q and q.strip():
            like = f"%{q.strip().lower()}%"
            clauses.append(
                "(LOWER(canonical_producer) LIKE ? OR LOWER(canonical_wine_name) LIKE ? "
                "OR LOWER(COALESCE(appellation, '')) LIKE ? OR LOWER(COALESCE(storage_location, '')) LIKE ? "
                "OR LOWER(COALESCE(tags_json, '')) LIKE ?)"
            )
            params.extend([like, like, like, like, like])

        where_sql = " AND ".join(clauses)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                f"SELECT * FROM cellar_bottles WHERE {where_sql} ORDER BY created_at DESC LIMIT ? OFFSET ?",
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
        """Partially updates a cellar bottle owned by principal, enforcing optional If-Match rev."""
        if self._pg_store is not None:
            return self._pg_store.update_cellar_bottle(
                bottle_id, device_id, updates, user_id=user_id, expected_rev=expected_rev
            )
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
                set_parts.append("tags_json = ?")
                values.append(json.dumps(clean_tags))
            elif k == "remind":
                set_parts.append("remind = ?")
                values.append(1 if v else 0)
            else:
                set_parts.append(f"{k} = ?")
                values.append(v)

        where_owner, owner_params = _sqlite_owner_clause(device_id, user_id)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(f"SELECT * FROM cellar_bottles WHERE id = ? AND {where_owner}", (bottle_id, *owner_params))
            existing = cur.fetchone()
            if not existing:
                return None
            current_rev = int(existing["rev"] or 1)
            if expected_rev is not None and current_rev != expected_rev:
                raise RevisionConflictError(current_rev)
            if not set_parts:
                return self._hydrate_cellar_row(existing)

            set_parts.append("rev = rev + 1")
            set_parts.append("updated_at = ?")
            values.append(datetime.now(timezone.utc).isoformat())
            values.extend([bottle_id, *owner_params])
            cur.execute(
                f"UPDATE cellar_bottles SET {', '.join(set_parts)} WHERE id = ? AND {where_owner}",
                tuple(values),
            )
            con.commit()
            cur.execute(f"SELECT * FROM cellar_bottles WHERE id = ? AND {where_owner}", (bottle_id, *owner_params))
            row = cur.fetchone()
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
        """Atomically decrements bottle_count (marking consumed at 0) and logs an optional tasting note."""
        if self._pg_store is not None:
            return self._pg_store.consume_cellar_bottle(
                bottle_id=bottle_id, device_id=device_id, quantity=quantity,
                note=note, occasion=occasion, rating_private=rating_private, user_id=user_id,
            )
        import uuid
        now_iso = datetime.now(timezone.utc).isoformat()
        where_owner, owner_params = _sqlite_owner_clause(device_id, user_id)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(f"SELECT * FROM cellar_bottles WHERE id = ? AND {where_owner}", (bottle_id, *owner_params))
            row = cur.fetchone()
            if not row:
                return None

            current_qty = int(row["bottle_count"] or 0)
            new_qty = max(0, current_qty - max(1, int(quantity)))
            new_status = "consumed" if new_qty == 0 else (row["status"] or "in_cellar")

            cur.execute(
                f"UPDATE cellar_bottles SET bottle_count = ?, status = ?, updated_at = ? WHERE id = ? AND {where_owner}",
                (new_qty, new_status, now_iso, bottle_id, *owner_params),
            )

            journal_entry = None
            has_journal = any(x is not None and str(x).strip() != "" for x in (note, occasion, rating_private))
            if has_journal:
                entry_id = f"jrn_{uuid.uuid4().hex[:12]}"
                headline = f"{row['canonical_producer']} {row['canonical_wine_name']}".strip()
                cur.execute("""
                    INSERT INTO journal_entries (
                        id, device_id, user_id, bottle_id, wine_headline, vintage,
                        occasion, rating_private, note, consumed_at, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    entry_id,
                    device_id or "account",
                    user_id,
                    bottle_id,
                    headline,
                    row["vintage"],
                    occasion.strip() if occasion else None,
                    rating_private,
                    note.strip() if note else None,
                    now_iso,
                    now_iso,
                ))
                cur.execute("SELECT * FROM journal_entries WHERE id = ?", (entry_id,))
                jrow = cur.fetchone()
                if jrow:
                    journal_entry = dict(jrow)

            con.commit()
            cur.execute(f"SELECT * FROM cellar_bottles WHERE id = ? AND {where_owner}", (bottle_id, *owner_params))
            updated_row = cur.fetchone()

        return {
            "bottle": self._hydrate_cellar_row(updated_row),
            "journal_entry": journal_entry,
        }

    def get_cellar_stats(
        self,
        device_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Aggregates cellar counts by wine_type and computed drink_status."""
        if self._pg_store is not None:
            return self._pg_store.get_cellar_stats(device_id=device_id, user_id=user_id)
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
        """Returns private tasting journal entries for owner."""
        if self._pg_store is not None:
            return self._pg_store.get_journal_entries(device_id=device_id, limit=limit, offset=offset, user_id=user_id)
        where_owner, owner_params = _sqlite_owner_clause(device_id, user_id)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                f"SELECT * FROM journal_entries WHERE {where_owner} ORDER BY consumed_at DESC LIMIT ? OFFSET ?",
                (*owner_params, limit, offset),
            )
            return [dict(r) for r in cur.fetchall()]

    def delete_journal_entry(
        self,
        entry_id: str,
        device_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> bool:
        if self._pg_store is not None:
            return self._pg_store.delete_journal_entry(entry_id, device_id=device_id, user_id=user_id)
        where_owner, owner_params = _sqlite_owner_clause(device_id, user_id)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(f"DELETE FROM journal_entries WHERE id = ? AND {where_owner}", (entry_id, *owner_params))
            con.commit()
            return cur.rowcount > 0

    def count_cellar_bottles(
        self,
        device_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> int:
        """Returns the total number of cellar entries owned by principal."""
        if self._pg_store is not None:
            return self._pg_store.count_cellar_bottles(device_id=device_id, user_id=user_id)
        where_owner, owner_params = _sqlite_owner_clause(device_id, user_id)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(f"SELECT COUNT(*) FROM cellar_bottles WHERE {where_owner}", tuple(owner_params))
            return int(cur.fetchone()[0])

    def delete_cellar_bottle(
        self,
        bottle_id: str,
        device_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> bool:
        """Deletes a bottle from the cellar inventory matching owner."""
        if self._pg_store is not None:
            return self._pg_store.delete_cellar_bottle(bottle_id, device_id=device_id, user_id=user_id)
        where_owner, owner_params = _sqlite_owner_clause(device_id, user_id)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(f"DELETE FROM cellar_bottles WHERE id = ? AND {where_owner}", (bottle_id, *owner_params))
            con.commit()
            return cur.rowcount > 0

    def delete_device_data(self, device_id: str) -> None:
        """Deletes guest-only scan history, cellar bottles, and journal entries for device_id."""
        if self._pg_store is not None:
            return self._pg_store.delete_device_data(device_id=device_id)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute("DELETE FROM scan_history WHERE device_id = ? AND user_id IS NULL", (device_id,))
            cur.execute("DELETE FROM cellar_bottles WHERE device_id = ? AND user_id IS NULL", (device_id,))
            cur.execute("DELETE FROM journal_entries WHERE device_id = ? AND user_id IS NULL", (device_id,))
            con.commit()

    def reserve_daily_scan(self, limit: Optional[int] = None, day_str: Optional[str] = None) -> bool:
        """Atomically increments today's scan count if under DAILY_SCAN_LIMIT."""
        if self._pg_store is not None:
            return self._pg_store.reserve_daily_scan(limit=limit, day_str=day_str)
        daily_limit = limit if limit is not None else int(os.getenv("DAILY_SCAN_LIMIT", "300"))
        day = day_str or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute("""
                INSERT INTO usage (day, scans) VALUES (?, 1)
                ON CONFLICT(day) DO UPDATE SET scans = scans + 1
                WHERE usage.scans < ?
            """, (day, daily_limit))
            con.commit()
            return cur.rowcount == 1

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
        """Persists per-scan cost, token usage, model, latency, and escalation telemetry."""
        if self._pg_store is not None:
            return self._pg_store.record_scan_event(
                principal_key=principal_key,
                kind=kind,
                model=model,
                photos=photos,
                prompt_tokens=prompt_tokens,
                output_tokens=output_tokens,
                latency_ms=latency_ms,
                cost_usd=cost_usd,
                tier=tier,
                charged=charged,
                refunded=refunded,
                idempotency_key=idempotency_key,
                refine_of=refine_of,
                escalated=escalated,
            )
        import uuid
        event_id = f"evt_{uuid.uuid4().hex[:14]}"
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                """
                INSERT INTO scan_events (
                    id, principal_key, kind, created_at, model, photos,
                    prompt_tokens, output_tokens, latency_ms, cost_usd,
                    tier, charged, refunded, idempotency_key, refine_of, escalated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    principal_key,
                    kind,
                    now_iso,
                    model,
                    int(photos),
                    int(prompt_tokens),
                    int(output_tokens),
                    float(latency_ms),
                    float(cost_usd),
                    tier,
                    1 if charged else 0,
                    1 if refunded else 0,
                    idempotency_key,
                    refine_of,
                    1 if escalated else 0,
                ),
            )
            con.commit()
        return event_id

    def get_scan_events_summary(self, days: int = 30) -> List[Dict[str, Any]]:
        """Aggregates scan counts, latency, token usage, and cost by UTC day & model."""
        if self._pg_store is not None:
            return self._pg_store.get_scan_events_summary(days=days)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                """
                SELECT
                    SUBSTR(created_at, 1, 10) AS day,
                    COALESCE(model, 'unknown') AS model,
                    COUNT(*) AS scans,
                    SUM(CASE WHEN tier = 'unidentified' THEN 1 ELSE 0 END) AS unidentified_scans,
                    SUM(CASE WHEN escalated = 1 THEN 1 ELSE 0 END) AS escalated_scans,
                    COALESCE(SUM(prompt_tokens), 0) AS total_prompt_tokens,
                    COALESCE(SUM(output_tokens), 0) AS total_output_tokens,
                    ROUND(COALESCE(AVG(latency_ms), 0), 1) AS avg_latency_ms,
                    ROUND(COALESCE(SUM(cost_usd), 0), 6) AS total_cost_usd
                FROM scan_events
                WHERE created_at >= datetime('now', ?)
                GROUP BY 1, 2
                ORDER BY 1 DESC, 3 DESC
                """,
                (f"-{int(days)} days",),
            )
            return [dict(r) for r in cur.fetchall()]

    # -------------------------------------------------------------
    # Phase 2: Entitlements, Billing Events, Atomic Quotas & Idempotency
    # -------------------------------------------------------------
    def get_entitlement(self, user_id: str) -> Optional[Dict[str, Any]]:
        if self._pg_store is not None:
            return self._pg_store.get_entitlement(user_id)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute("SELECT * FROM entitlements WHERE user_id = ?", (user_id,))
            row = cur.fetchone()
            if not row:
                return None
            d = dict(row)
            d["will_renew"] = bool(d.get("will_renew"))
            return d

    def upsert_entitlement(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        if self._pg_store is not None:
            return self._pg_store.upsert_entitlement(user_id, data)
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                """
                INSERT INTO entitlements (
                    user_id, plan, status, product_id, period_type, store, environment,
                    original_txn_id, purchased_at, expires_at, grace_until, will_renew,
                    last_event_id, last_event_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    plan = excluded.plan,
                    status = excluded.status,
                    product_id = COALESCE(excluded.product_id, entitlements.product_id),
                    period_type = COALESCE(excluded.period_type, entitlements.period_type),
                    store = COALESCE(excluded.store, entitlements.store),
                    environment = COALESCE(excluded.environment, entitlements.environment),
                    original_txn_id = COALESCE(excluded.original_txn_id, entitlements.original_txn_id),
                    purchased_at = COALESCE(excluded.purchased_at, entitlements.purchased_at),
                    expires_at = excluded.expires_at,
                    grace_until = excluded.grace_until,
                    will_renew = excluded.will_renew,
                    last_event_id = COALESCE(excluded.last_event_id, entitlements.last_event_id),
                    last_event_at = COALESCE(excluded.last_event_at, entitlements.last_event_at),
                    updated_at = excluded.updated_at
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
                    1 if data.get("will_renew") else 0,
                    data.get("last_event_id"),
                    data.get("last_event_at"),
                    now_iso,
                ),
            )
            con.commit()
            cur.execute("SELECT * FROM entitlements WHERE user_id = ?", (user_id,))
            d = dict(cur.fetchone())
            d["will_renew"] = bool(d.get("will_renew"))
            return d

    def record_billing_event(
        self,
        event_id: str,
        user_id: Optional[str],
        event_type: str,
        environment: Optional[str],
        payload: Dict[str, Any],
    ) -> bool:
        if self._pg_store is not None:
            return self._pg_store.record_billing_event(event_id, user_id, event_type, environment, payload)
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                """
                INSERT OR IGNORE INTO billing_events (event_id, user_id, type, environment, payload, received_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (event_id, user_id, event_type, environment, json.dumps(payload), now_iso),
            )
            con.commit()
            return cur.rowcount == 1

    def mark_billing_event_processed(self, event_id: str, error: Optional[str] = None) -> None:
        if self._pg_store is not None:
            return self._pg_store.mark_billing_event_processed(event_id, error=error)
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                "UPDATE billing_events SET processed_at = ?, error = ? WHERE event_id = ?",
                (now_iso, error, event_id),
            )
            con.commit()

    def atomic_increment_usage(
        self,
        principal_key: str,
        kind: str,
        period_key: str,
        limit: int,
    ) -> Optional[int]:
        if self._pg_store is not None:
            return self._pg_store.atomic_increment_usage(principal_key, kind, period_key, limit)
        if limit <= 0:
            return None
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                """
                INSERT INTO usage_counters (principal_key, kind, period_key, used, updated_at)
                VALUES (?, ?, ?, 1, ?)
                ON CONFLICT(principal_key, kind, period_key) DO UPDATE
                    SET used = usage_counters.used + 1, updated_at = excluded.updated_at
                WHERE usage_counters.used < ?
                """,
                (principal_key, kind, period_key, now_iso, int(limit)),
            )
            changed = cur.rowcount
            con.commit()
            if changed != 1:
                return None
            cur.execute(
                "SELECT used FROM usage_counters WHERE principal_key = ? AND kind = ? AND period_key = ?",
                (principal_key, kind, period_key),
            )
            row = cur.fetchone()
            return int(row["used"]) if row else None

    def decrement_usage(self, principal_key: str, kind: str, period_key: str) -> int:
        if self._pg_store is not None:
            return self._pg_store.decrement_usage(principal_key, kind, period_key)
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                """
                UPDATE usage_counters
                SET used = MAX(0, used - 1), updated_at = ?
                WHERE principal_key = ? AND kind = ? AND period_key = ?
                """,
                (now_iso, principal_key, kind, period_key),
            )
            con.commit()
            cur.execute(
                "SELECT used FROM usage_counters WHERE principal_key = ? AND kind = ? AND period_key = ?",
                (principal_key, kind, period_key),
            )
            row = cur.fetchone()
            return int(row["used"]) if row else 0

    def get_usage_count(self, principal_key: str, kind: str, period_key: str) -> int:
        if self._pg_store is not None:
            return self._pg_store.get_usage_count(principal_key, kind, period_key)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                "SELECT used FROM usage_counters WHERE principal_key = ? AND kind = ? AND period_key = ?",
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
        if self._pg_store is not None:
            return self._pg_store.reset_usage_counter(principal_key, kind, period_key)
        with self.get_user_connection() as con:
            cur = con.cursor()
            if period_key:
                cur.execute(
                    "DELETE FROM usage_counters WHERE principal_key = ? AND kind = ? AND period_key = ?",
                    (principal_key, kind, period_key),
                )
            else:
                cur.execute(
                    "DELETE FROM usage_counters WHERE principal_key = ? AND kind = ?",
                    (principal_key, kind),
                )
            removed = cur.rowcount
            con.commit()
            return removed

    def count_unidentified_refunds_today(self, principal_key: str, day_str: str) -> int:
        if self._pg_store is not None:
            return self._pg_store.count_unidentified_refunds_today(principal_key, day_str)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                """
                SELECT COUNT(*) FROM scan_events
                WHERE principal_key = ?
                  AND refunded = 1
                  AND tier = 'unidentified'
                  AND SUBSTR(created_at, 1, 10) = ?
                """,
                (principal_key, day_str),
            )
            return int(cur.fetchone()[0])

    def get_today_spend_usd(self, day_str: str) -> float:
        if self._pg_store is not None:
            return self._pg_store.get_today_spend_usd(day_str)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                "SELECT COALESCE(SUM(cost_usd), 0) FROM scan_events WHERE SUBSTR(created_at, 1, 10) = ?",
                (day_str,),
            )
            return float(cur.fetchone()[0] or 0.0)

    def get_idempotent_response(
        self,
        principal_key: str,
        idem_key: str,
        ttl_minutes: int = 10,
    ) -> Optional[Dict[str, Any]]:
        if self._pg_store is not None:
            return self._pg_store.get_idempotent_response(principal_key, idem_key, ttl_minutes=ttl_minutes)
        from datetime import timedelta
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=int(ttl_minutes))).isoformat()
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                """
                SELECT response_json FROM idempotency_keys
                WHERE principal_key = ? AND idem_key = ? AND created_at >= ?
                """,
                (principal_key, idem_key, cutoff),
            )
            row = cur.fetchone()
            return json.loads(row["response_json"]) if row else None

    def save_idempotent_response(
        self,
        principal_key: str,
        idem_key: str,
        scan_id: Optional[str],
        response_dict: Dict[str, Any],
    ) -> None:
        if self._pg_store is not None:
            return self._pg_store.save_idempotent_response(principal_key, idem_key, scan_id, response_dict)
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                """
                INSERT INTO idempotency_keys (principal_key, idem_key, scan_id, response_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(principal_key, idem_key) DO UPDATE SET
                    scan_id = excluded.scan_id,
                    response_json = excluded.response_json,
                    created_at = excluded.created_at
                """,
                (principal_key, idem_key, scan_id, json.dumps(response_dict), now_iso),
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
        if self._pg_store is not None:
            return self._pg_store.is_scan_refinable(
                scan_id, principal_key, device_id, user_id, max_age_minutes=max_age_minutes
            )
        from datetime import timedelta
        where_owner, owner_params = _sqlite_owner_clause(device_id, user_id)
        with self.get_user_connection() as con:
            cur = con.cursor()
            cur.execute(
                f"SELECT created_at FROM scan_history WHERE id = ? AND {where_owner}",
                (scan_id, *owner_params),
            )
            row = cur.fetchone()
            if not row:
                return False
            raw_created = str(row["created_at"] or "")
            try:
                created_dt = datetime.fromisoformat(raw_created.replace("Z", "+00:00"))
                if created_dt.tzinfo is None:
                    created_dt = created_dt.replace(tzinfo=timezone.utc)
                if datetime.now(timezone.utc) - created_dt > timedelta(minutes=int(max_age_minutes)):
                    return False
            except Exception:
                return False

            cur.execute(
                "SELECT 1 FROM scan_events WHERE principal_key = ? AND refine_of = ? LIMIT 1",
                (principal_key, scan_id),
            )
            return cur.fetchone() is None


if __name__ == "__main__":
    db = SqliteWineDatabase()
    count = db.rebuild_catalog()
    print(f"[✓] Successfully seeded {count} wines into {db.catalog_db_path}")
