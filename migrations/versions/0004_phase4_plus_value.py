"""Phase 4 Plus value: Cellar v2 extended fields (profile_json, rev, purchase metadata, rating, remind, photo keys).

Revision ID: 0004_phase4_plus_value
Revises: 0003_phase2_billing
Create Date: 2026-12-15
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "0004_phase4_plus_value"
down_revision: Union[str, Sequence[str], None] = "0003_phase2_billing"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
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
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE cellar_bottles DROP COLUMN IF EXISTS photo_back_key;
        ALTER TABLE cellar_bottles DROP COLUMN IF EXISTS photo_front_key;
        ALTER TABLE cellar_bottles DROP COLUMN IF EXISTS photo_thumb_key;
        ALTER TABLE cellar_bottles DROP COLUMN IF EXISTS remind;
        ALTER TABLE cellar_bottles DROP COLUMN IF EXISTS rating;
        ALTER TABLE cellar_bottles DROP COLUMN IF EXISTS purchase_place;
        ALTER TABLE cellar_bottles DROP COLUMN IF EXISTS purchase_date;
        ALTER TABLE cellar_bottles DROP COLUMN IF EXISTS purchase_currency;
        ALTER TABLE cellar_bottles DROP COLUMN IF EXISTS purchase_price;
        ALTER TABLE cellar_bottles DROP COLUMN IF EXISTS profile_json;
        ALTER TABLE cellar_bottles DROP COLUMN IF EXISTS rev;
        """
    )
