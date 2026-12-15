-- WineLM v2 — Supabase PostgreSQL User Data Schema (P0-04)
-- Read-only canonical wine catalog remains bundled in app/data/wines.sqlite.
-- Run this once in the Supabase SQL Editor (or let PostgresUserStore auto-apply on startup).

CREATE TABLE IF NOT EXISTS scan_history (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    barcode TEXT,
    canonical_producer TEXT,
    canonical_wine_name TEXT,
    vintage INTEGER,
    tier TEXT,
    headline TEXT,
    response_json JSONB NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_scan_history_device_created
    ON scan_history (device_id, created_at DESC);

CREATE TABLE IF NOT EXISTS cellar_bottles (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL,
    wine_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    canonical_producer TEXT NOT NULL,
    canonical_wine_name TEXT NOT NULL,
    cuvee TEXT,
    vintage INTEGER,
    appellation TEXT,
    wine_type TEXT,
    bottle_count INTEGER NOT NULL DEFAULT 1,
    storage_location TEXT,
    user_notes TEXT,
    drink_window TEXT,
    drink_from_year INTEGER,
    drink_to_year INTEGER,
    peak_year INTEGER,
    status TEXT NOT NULL DEFAULT 'in_cellar',
    tags_json JSONB NOT NULL DEFAULT '[]'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_cellar_device_created
    ON cellar_bottles (device_id, created_at DESC);

CREATE TABLE IF NOT EXISTS journal_entries (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL,
    bottle_id TEXT,
    wine_headline TEXT NOT NULL,
    vintage INTEGER,
    occasion TEXT,
    rating_private INTEGER,
    note TEXT,
    consumed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_journal_device_consumed
    ON journal_entries (device_id, consumed_at DESC);

CREATE TABLE IF NOT EXISTS usage (
    day TEXT PRIMARY KEY,
    scans INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS scan_events (
    id TEXT PRIMARY KEY,
    principal_key TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'scan',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    model TEXT,
    photos INTEGER NOT NULL DEFAULT 1,
    prompt_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    latency_ms DOUBLE PRECISION NOT NULL DEFAULT 0,
    cost_usd DOUBLE PRECISION NOT NULL DEFAULT 0,
    tier TEXT,
    charged BOOLEAN NOT NULL DEFAULT TRUE,
    refunded BOOLEAN NOT NULL DEFAULT FALSE,
    idempotency_key TEXT,
    refine_of TEXT,
    escalated BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_scan_events_created
    ON scan_events (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_scan_events_principal
    ON scan_events (principal_key, created_at DESC);

-- Defense in depth: enable Row-Level Security so an exposed Supabase anon key
-- cannot read or write any user rows. FastAPI connects via server-only DATABASE_URL.
ALTER TABLE scan_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE cellar_bottles ENABLE ROW LEVEL SECURITY;
ALTER TABLE journal_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE usage ENABLE ROW LEVEL SECURITY;
ALTER TABLE scan_events ENABLE ROW LEVEL SECURITY;
