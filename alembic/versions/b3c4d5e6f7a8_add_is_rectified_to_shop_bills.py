"""Add is_rectified and rectified_at to shop_bills

Revision ID: b3c4d5e6f7a8
Revises: f8b7c9d0e1a2
Create Date: 2026-11-21 15:38:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'b3c4d5e6f7a8'
down_revision: Union[str, Sequence[str], None] = 'f8b7c9d0e1a2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE shop_bills 
        ADD COLUMN IF NOT EXISTS is_rectified BOOLEAN DEFAULT FALSE NOT NULL,
        ADD COLUMN IF NOT EXISTS rectified_at TIMESTAMPTZ;

    CREATE INDEX IF NOT EXISTS idx_shop_bills_rectified 
        ON shop_bills(shop_id, is_rectified);
    """)


def downgrade() -> None:
    op.execute("""
    DROP INDEX IF EXISTS idx_shop_bills_rectified;
    ALTER TABLE shop_bills 
        DROP COLUMN IF EXISTS is_rectified,
        DROP COLUMN IF EXISTS rectified_at;
    """)
