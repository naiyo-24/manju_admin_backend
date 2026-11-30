"""Add upi_id to shop_settings

Revision ID: c4d5e6f7a8b9
Revises: b3c4d5e6f7a8
Create Date: 2026-11-27 12:33:30.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c4d5e6f7a8b9'
down_revision: Union[str, Sequence[str], None] = 'b3c4d5e6f7a8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE shop_settings
        ADD COLUMN IF NOT EXISTS upi_id VARCHAR(100);
    """)


def downgrade() -> None:
    op.execute("""
    ALTER TABLE shop_settings
        DROP COLUMN IF EXISTS upi_id;
    """)
