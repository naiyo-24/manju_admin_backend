"""Sync banners, doctor_departments, and doctors columns

Revision ID: d9e0f1a2b3c4
Revises: c4d5e6f7a8b9
Create Date: 2026-12-17 13:05:00.000000

"""
from typing import Sequence, Union
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d9e0f1a2b3c4"
down_revision: Union[str, Sequence[str], None] = "c4d5e6f7a8b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Sync banners table (ensure title exists and action_url is removed)
    op.execute(
        """
        ALTER TABLE banners
            ADD COLUMN IF NOT EXISTS title VARCHAR,
            ADD COLUMN IF NOT EXISTS is_active BOOLEAN DEFAULT TRUE,
            ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT NOW(),
            DROP COLUMN IF EXISTS action_url;
        """
    )

    # 2. Ensure doctor_departments table and indexes exist
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS doctor_departments (
            id UUID PRIMARY KEY,
            tenant_id UUID,
            name VARCHAR NOT NULL,
            key VARCHAR NOT NULL,
            icon_key VARCHAR NOT NULL DEFAULT 'medical_services',
            is_active BOOLEAN DEFAULT TRUE,
            sort_order INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT NOW()
        );
        CREATE INDEX IF NOT EXISTS ix_doctor_departments_tenant_id
            ON doctor_departments (tenant_id);
        CREATE INDEX IF NOT EXISTS ix_doctor_departments_key
            ON doctor_departments (key);
        """
    )

    # 3. Sync doctors table with qualification, hospitals, chamber, and department_id FK
    op.execute(
        """
        ALTER TABLE doctors
            ADD COLUMN IF NOT EXISTS qualification VARCHAR,
            ADD COLUMN IF NOT EXISTS hospitals JSONB DEFAULT '[]'::jsonb,
            ADD COLUMN IF NOT EXISTS chamber_location VARCHAR,
            ADD COLUMN IF NOT EXISTS is_in_chamber BOOLEAN NOT NULL DEFAULT FALSE,
            ADD COLUMN IF NOT EXISTS available_at JSONB NOT NULL DEFAULT '[]'::jsonb,
            ADD COLUMN IF NOT EXISTS department_id UUID
                REFERENCES doctor_departments(id) ON DELETE SET NULL;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE doctors
            DROP COLUMN IF EXISTS department_id,
            DROP COLUMN IF EXISTS is_in_chamber,
            DROP COLUMN IF EXISTS chamber_location;
        """
    )
    op.execute(
        """
        ALTER TABLE banners
            ADD COLUMN IF NOT EXISTS action_url VARCHAR;
        """
    )
