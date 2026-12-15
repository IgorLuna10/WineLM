"""Phase 2 billing: entitlements, billing_events, usage_counters, idempotency_keys, and RLS.

Revision ID: 0003_phase2_billing
Revises: 0002_phase1_accounts
Create Date: 2026-12-15
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "0003_phase2_billing"
down_revision: Union[str, Sequence[str], None] = "0002_phase1_accounts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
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

        ALTER TABLE entitlements ENABLE ROW LEVEL SECURITY;
        ALTER TABLE billing_events ENABLE ROW LEVEL SECURITY;
        ALTER TABLE usage_counters ENABLE ROW LEVEL SECURITY;
        ALTER TABLE idempotency_keys ENABLE ROW LEVEL SECURITY;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS idempotency_keys;
        DROP TABLE IF EXISTS usage_counters;
        DROP TABLE IF EXISTS billing_events;
        DROP TABLE IF EXISTS entitlements;
        """
    )
