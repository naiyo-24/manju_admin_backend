"""Add gst_filings table

Revision ID: f8b7c9d0e1a2
Revises: e7c8d9a0b1c2
Create Date: 2026-11-18 15:59:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'f8b7c9d0e1a2'
down_revision: Union[str, Sequence[str], None] = 'e7c8d9a0b1c2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create gst_filings table if it doesn't already exist
    op.execute("""
    CREATE TABLE IF NOT EXISTS gst_filings (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        shop_id UUID NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
        shop_name VARCHAR(255) NOT NULL,
        gst_number VARCHAR(50) NOT NULL,
        turnover VARCHAR(100),
        duration_months VARCHAR(100) NOT NULL,
        file_name VARCHAR(255) NOT NULL,
        file_path VARCHAR(500) NOT NULL,
        file_size BIGINT NOT NULL DEFAULT 0,
        file_type VARCHAR(100),
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );

    CREATE INDEX IF NOT EXISTS idx_gst_filings_shop_id 
        ON gst_filings(shop_id);

    CREATE INDEX IF NOT EXISTS idx_gst_filings_shop_created 
        ON gst_filings(shop_id, created_at DESC);

    -- Ensure turnover column is nullable if table already existed
    ALTER TABLE gst_filings ALTER COLUMN turnover DROP NOT NULL;
    """)


def downgrade() -> None:
    op.execute("""
    DROP TABLE IF EXISTS gst_filings CASCADE;
    """)
