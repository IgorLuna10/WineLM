-- WineLM v2 — Supabase PostgreSQL User Data Schema (P0-04)
-- Read-only canonical wine catalog remains bundled in app/data/wines.sqlite.
-- Run this once in the Supabase SQL Editor (or let PostgresUserStore auto-apply on startup).

CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY,
    email TEXT,
    display_name TEXT,
    locale TEXT NOT NULL DEFAULT 'en',
    units TEXT NOT NULL DEFAULT 'metric',
    onboarding_flags JSONB NOT NULL DEFAULT '{}'::jsonb,
    apple_refresh_token_enc TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS devices (
    device_id TEXT PRIMARY KEY,
    user_id TEXT,
    claimed_by_user_id TEXT,
    first_seen TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_seen TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    app_version TEXT,
    os_version TEXT,
    attest_state TEXT
);

CREATE INDEX IF NOT EXISTS idx_devices_user_id ON devices (user_id);

CREATE TABLE IF NOT EXISTS scan_history (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL,
    user_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    barcode TEXT,
    canonical_producer TEXT,
    canonical_wine_name TEXT,
    vintage INTEGER,
    tier TEXT,
    headline TEXT,
    response_json JSONB NOT NULL
);

ALTER TABLE scan_history ADD COLUMN IF NOT EXISTS user_id TEXT;

CREATE INDEX IF NOT EXISTS idx_scan_history_device_created
    ON scan_history (device_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_scan_history_user_created
    ON scan_history (user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS cellar_bottles (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL,
    user_id TEXT,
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
    tags_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    rev INTEGER NOT NULL DEFAULT 1,
    profile_json JSONB,
    purchase_price DOUBLE PRECISION,
    purchase_currency TEXT,
    purchase_date TEXT,
    purchase_place TEXT,
    rating DOUBLE PRECISION,
    remind BOOLEAN NOT NULL DEFAULT FALSE,
    photo_thumb_key TEXT,
    photo_front_key TEXT,
    photo_back_key TEXT
);

ALTER TABLE cellar_bottles ADD COLUMN IF NOT EXISTS user_id TEXT;
ALTER TABLE cellar_bottles ADD COLUMN IF NOT EXISTS rev INTEGER NOT NULL DEFAULT 1;
ALTER TABLE cellar_bottles ADD COLUMN IF NOT EXISTS profile_json JSONB;
ALTER TABLE cellar_bottles ADD COLUMN IF NOT EXISTS purchase_price DOUBLE PRECISION;
ALTER TABLE cellar_bottles ADD COLUMN IF NOT EXISTS purchase_currency TEXT;
ALTER TABLE cellar_bottles ADD COLUMN IF NOT EXISTS purchase_date TEXT;
ALTER TABLE cellar_bottles ADD COLUMN IF NOT EXISTS purchase_place TEXT;
ALTER TABLE cellar_bottles ADD COLUMN IF NOT EXISTS rating DOUBLE PRECISION;
ALTER TABLE cellar_bottles ADD COLUMN IF NOT EXISTS remind BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE cellar_bottles ADD COLUMN IF NOT EXISTS photo_thumb_key TEXT;
ALTER TABLE cellar_bottles ADD COLUMN IF NOT EXISTS photo_front_key TEXT;
ALTER TABLE cellar_bottles ADD COLUMN IF NOT EXISTS photo_back_key TEXT;

CREATE INDEX IF NOT EXISTS idx_cellar_device_created
    ON cellar_bottles (device_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_cellar_user_created
    ON cellar_bottles (user_id, created_at DESC);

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
    consumed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE journal_entries ADD COLUMN IF NOT EXISTS user_id TEXT;

CREATE INDEX IF NOT EXISTS idx_journal_device_consumed
    ON journal_entries (device_id, consumed_at DESC);
CREATE INDEX IF NOT EXISTS idx_journal_user_consumed
    ON journal_entries (user_id, consumed_at DESC);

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

CREATE TABLE IF NOT EXISTS entitlements (
    user_id TEXT PRIMARY KEY,
    plan TEXT NOT NULL DEFAULT 'free',
    status TEXT NOT NULL DEFAULT 'expired',
    product_id TEXT,
    period_type TEXT,
    store TEXT,
    environment TEXT,
    original_txn_id TEXT,
    purchased_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    grace_until TIMESTAMPTZ,
    will_renew BOOLEAN NOT NULL DEFAULT FALSE,
    last_event_id TEXT,
    last_event_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS billing_events (
    event_id TEXT PRIMARY KEY,
    user_id TEXT,
    type TEXT NOT NULL,
    environment TEXT,
    payload JSONB NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    processed_at TIMESTAMPTZ,
    error TEXT
);

CREATE INDEX IF NOT EXISTS idx_billing_events_user
    ON billing_events (user_id, received_at DESC);

CREATE TABLE IF NOT EXISTS usage_counters (
    principal_key TEXT NOT NULL,
    kind TEXT NOT NULL,
    period_key TEXT NOT NULL,
    used INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (principal_key, kind, period_key)
);

CREATE TABLE IF NOT EXISTS idempotency_keys (
    principal_key TEXT NOT NULL,
    idem_key TEXT NOT NULL,
    scan_id TEXT,
    response_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (principal_key, idem_key)
);

CREATE INDEX IF NOT EXISTS idx_idempotency_created
    ON idempotency_keys (created_at DESC);

-- Defense in depth: enable Row-Level Security so an exposed Supabase anon key
-- cannot read or write any user rows. FastAPI connects via server-only DATABASE_URL.
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE devices ENABLE ROW LEVEL SECURITY;
ALTER TABLE scan_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE cellar_bottles ENABLE ROW LEVEL SECURITY;
ALTER TABLE journal_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE usage ENABLE ROW LEVEL SECURITY;
ALTER TABLE scan_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE entitlements ENABLE ROW LEVEL SECURITY;
ALTER TABLE billing_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE usage_counters ENABLE ROW LEVEL SECURITY;
ALTER TABLE idempotency_keys ENABLE ROW LEVEL SECURITY;
