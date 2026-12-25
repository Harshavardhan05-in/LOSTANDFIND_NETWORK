"""Add verification question flags and claim_appeals table.

Revision ID: 20261222_02_verify_improve
Revises: 20261222_01_reporter_phone
Create Date: 2026-12-22 17:45:00.000000
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20261222_02_verify_improve"
down_revision = "20261222_01_reporter_phone"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Safely extend verification_questions and create claim_appeals."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "verification_questions" in tables:
        existing_cols = {col["name"] for col in inspector.get_columns("verification_questions")}
        if "is_active" not in existing_cols:
            op.add_column(
                "verification_questions",
                sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            )
        if "source_template_key" not in existing_cols:
            op.add_column(
                "verification_questions",
                sa.Column("source_template_key", sa.String(length=100), nullable=True),
            )
        existing_vq_indexes = {idx["name"] for idx in inspector.get_indexes("verification_questions")}
        if "ix_verification_questions_source_template_key" not in existing_vq_indexes:
            op.create_index(
                "ix_verification_questions_source_template_key",
                "verification_questions",
                ["source_template_key"],
            )
        if "uq_verification_questions_report_template" not in existing_vq_indexes:
            op.create_index(
                "uq_verification_questions_report_template",
                "verification_questions",
                ["report_id", "source_template_key"],
                unique=True,
                postgresql_where=sa.text("source_template_key IS NOT NULL"),
                sqlite_where=sa.text("source_template_key IS NOT NULL"),
            )

    if "claim_appeals" not in tables:
        op.create_table(
            "claim_appeals",
            sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
            sa.Column(
                "claim_id",
                sa.Uuid(),
                sa.ForeignKey("claims.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "appellant_id",
                sa.Uuid(),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "status",
                sa.String(length=30),
                nullable=False,
                server_default="submitted",
            ),
            sa.Column("appeal_reason", sa.Text(), nullable=False),
            sa.Column(
                "original_status",
                sa.String(length=40),
                nullable=False,
                server_default="rejected",
            ),
            sa.Column(
                "original_reviewer_id",
                sa.Uuid(),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("original_rejection_reason", sa.Text(), nullable=True),
            sa.Column("original_reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "assigned_reviewer_id",
                sa.Uuid(),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "decided_by_id",
                sa.Uuid(),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("decision_reason", sa.Text(), nullable=True),
            sa.Column("decision_notes", sa.Text(), nullable=True),
            sa.Column(
                "submitted_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
        )
        op.create_index("ix_claim_appeals_claim_id", "claim_appeals", ["claim_id"])
        op.create_index("ix_claim_appeals_appellant_id", "claim_appeals", ["appellant_id"])
        op.create_index("ix_claim_appeals_status", "claim_appeals", ["status"])
        op.create_index(
            "ix_claim_appeals_assigned_reviewer_id",
            "claim_appeals",
            ["assigned_reviewer_id"],
        )
        op.create_index(
            "uq_claim_active_appeal",
            "claim_appeals",
            ["claim_id"],
            unique=True,
            postgresql_where=sa.text("status IN ('submitted', 'under_review')"),
            sqlite_where=sa.text("status IN ('submitted', 'under_review')"),
        )


def downgrade() -> None:
    """Safely drop claim_appeals and added verification_questions columns."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "claim_appeals" in tables:
        existing_appeal_indexes = {idx["name"] for idx in inspector.get_indexes("claim_appeals")}
        for idx_name in (
            "uq_claim_active_appeal",
            "ix_claim_appeals_assigned_reviewer_id",
            "ix_claim_appeals_status",
            "ix_claim_appeals_appellant_id",
            "ix_claim_appeals_claim_id",
        ):
            if idx_name in existing_appeal_indexes:
                op.drop_index(idx_name, table_name="claim_appeals")
        op.drop_table("claim_appeals")

    if "verification_questions" in tables:
        existing_vq_indexes = {idx["name"] for idx in inspector.get_indexes("verification_questions")}
        for idx_name in (
            "uq_verification_questions_report_template",
            "ix_verification_questions_source_template_key",
        ):
            if idx_name in existing_vq_indexes:
                op.drop_index(idx_name, table_name="verification_questions")
        existing_cols = {col["name"] for col in inspector.get_columns("verification_questions")}
        if "source_template_key" in existing_cols:
            op.drop_column("verification_questions", "source_template_key")
        if "is_active" in existing_cols:
            op.drop_column("verification_questions", "is_active")
