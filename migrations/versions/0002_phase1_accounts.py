"""Phase 1 accounts: profiles, devices, user_id ownership on user tables, and RLS.

Revision ID: 0002_phase1_accounts
Revises: 0001_phase0_foundations
Create Date: 2026-12-15
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "0002_phase1_accounts"
down_revision: Union[str, Sequence[str], None] = "0001_phase0_foundations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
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

        ALTER TABLE scan_history ADD COLUMN IF NOT EXISTS user_id TEXT;
        CREATE INDEX IF NOT EXISTS idx_scan_history_user_created
            ON scan_history (user_id, created_at DESC);

        ALTER TABLE cellar_bottles ADD COLUMN IF NOT EXISTS user_id TEXT;
        CREATE INDEX IF NOT EXISTS idx_cellar_user_created
            ON cellar_bottles (user_id, created_at DESC);

        ALTER TABLE journal_entries ADD COLUMN IF NOT EXISTS user_id TEXT;
        CREATE INDEX IF NOT EXISTS idx_journal_user_consumed
            ON journal_entries (user_id, consumed_at DESC);

        ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
        ALTER TABLE devices ENABLE ROW LEVEL SECURITY;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP INDEX IF EXISTS idx_journal_user_consumed;
        ALTER TABLE journal_entries DROP COLUMN IF EXISTS user_id;

        DROP INDEX IF EXISTS idx_cellar_user_created;
        ALTER TABLE cellar_bottles DROP COLUMN IF EXISTS user_id;

        DROP INDEX IF EXISTS idx_scan_history_user_created;
        ALTER TABLE scan_history DROP COLUMN IF EXISTS user_id;

        DROP TABLE IF EXISTS devices;
        DROP TABLE IF EXISTS profiles;
        """
    )
