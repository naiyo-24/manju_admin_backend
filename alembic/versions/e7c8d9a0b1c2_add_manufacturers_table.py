"""Add manufacturers table and manufacturer_id to inventory_items

Revision ID: e7c8d9a0b1c2
Revises: None
Create Date: 2026-11-17 16:38:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'e7c8d9a0b1c2'
down_revision: Union[str, Sequence[str], None] = '6297e221ffe8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create manufacturers table if it doesn't already exist
    op.execute("""
    CREATE TABLE IF NOT EXISTS manufacturers (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        shop_id UUID NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
        name VARCHAR(255) NOT NULL,
        short_code VARCHAR(50),
        is_deleted SMALLINT NOT NULL DEFAULT 0,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );

    CREATE INDEX IF NOT EXISTS idx_manufacturers_shop_active 
        ON manufacturers(shop_id, is_deleted);

    CREATE INDEX IF NOT EXISTS idx_manufacturers_shop_name 
        ON manufacturers(shop_id, name);

    -- 2. Add manufacturer_id column to inventory_items
    ALTER TABLE inventory_items 
        ADD COLUMN IF NOT EXISTS manufacturer_id UUID REFERENCES manufacturers(id) ON DELETE SET NULL;

    CREATE INDEX IF NOT EXISTS idx_inventory_items_manufacturer_id 
        ON inventory_items(manufacturer_id);
    """)


def downgrade() -> None:
    op.execute("""
    ALTER TABLE inventory_items DROP COLUMN IF EXISTS manufacturer_id;
    DROP TABLE IF EXISTS manufacturers CASCADE;
    """)
