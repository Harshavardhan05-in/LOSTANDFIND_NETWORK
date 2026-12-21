"""Add nullable reporter_phone column to reports table.

Revision ID: 20261222_01_reporter_phone
Revises:
Create Date: 2026-12-22 02:20:00.000000
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20261222_01_reporter_phone"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add reporter_phone column to reports if not already present."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_columns = {col["name"] for col in inspector.get_columns("reports")}
    if "reporter_phone" not in existing_columns:
        op.add_column(
            "reports",
            sa.Column("reporter_phone", sa.String(length=25), nullable=True),
        )


def downgrade() -> None:
    """Remove reporter_phone column from reports if present."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_columns = {col["name"] for col in inspector.get_columns("reports")}
    if "reporter_phone" in existing_columns:
        op.drop_column("reports", "reporter_phone")
