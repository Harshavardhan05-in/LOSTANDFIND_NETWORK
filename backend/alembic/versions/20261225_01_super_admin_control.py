"""Add Super Admin audit metadata, hash chain, user token_version, and deleted_records table.

Revision ID: 20261225_01_admin_control
Revises: 20261222_02_verify_improve
Create Date: 2026-12-25 16:50:00.000000
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20261225_01_admin_control"
down_revision = "20261222_02_verify_improve"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Additively extend audit_logs and users, and create deleted_records."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "users" in tables:
        user_cols = {c["name"] for c in inspector.get_columns("users")}
        if "token_version" not in user_cols:
            op.add_column(
                "users",
                sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"),
            )
        if "deleted_at" not in user_cols:
            op.add_column(
                "users",
                sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
            )

    if "audit_logs" in tables:
        audit_cols = {c["name"] for c in inspector.get_columns("audit_logs")}
        additions = [
            ("actor_email", sa.String(length=255), True, None),
            ("actor_name", sa.String(length=255), True, None),
            ("actor_role", sa.String(length=50), True, None),
            ("entity_label", sa.String(length=255), True, None),
            ("outcome", sa.String(length=20), False, sa.text("'SUCCESS'")),
            ("request_id", sa.String(length=64), True, None),
            ("prev_hash", sa.String(length=64), True, None),
            ("entry_hash", sa.String(length=64), True, None),
        ]
        for col_name, col_type, nullable, server_default in additions:
            if col_name not in audit_cols:
                op.add_column(
                    "audit_logs",
                    sa.Column(col_name, col_type, nullable=nullable, server_default=server_default),
                )
        existing_idx = {i["name"] for i in inspector.get_indexes("audit_logs")}
        for idx_name, cols in (
            ("ix_audit_logs_outcome", ["outcome"]),
            ("ix_audit_logs_request_id", ["request_id"]),
            ("ix_audit_logs_entry_hash", ["entry_hash"]),
        ):
            if idx_name not in existing_idx:
                op.create_index(idx_name, "audit_logs", cols)

    if "deleted_records" not in tables:
        op.create_table(
            "deleted_records",
            sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
            sa.Column("entity_type", sa.String(length=60), nullable=False),
            sa.Column("entity_id", sa.Uuid(), nullable=False),
            sa.Column("entity_label", sa.String(length=255), nullable=True),
            sa.Column("owner_user_id", sa.Uuid(), nullable=True),
            sa.Column("storage_mode", sa.String(length=20), nullable=False, server_default="in_place"),
            sa.Column("previous_state", sa.JSON(), nullable=True),
            sa.Column("snapshot_json", sa.JSON(), nullable=True),
            sa.Column("file_path", sa.String(length=500), nullable=True),
            sa.Column("reason", sa.Text(), nullable=False),
            sa.Column("deleted_by_id", sa.Uuid(), nullable=True),
            sa.Column("deleted_by_email", sa.String(length=255), nullable=True),
            sa.Column(
                "deleted_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.Column(
                "is_restored",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
            sa.Column("restored_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("restored_by_id", sa.Uuid(), nullable=True),
            sa.Column("restored_by_email", sa.String(length=255), nullable=True),
        )
        op.create_index("ix_deleted_records_entity_type", "deleted_records", ["entity_type"])
        op.create_index("ix_deleted_records_entity_id", "deleted_records", ["entity_id"])
        op.create_index("ix_deleted_records_owner_user_id", "deleted_records", ["owner_user_id"])
        op.create_index("ix_deleted_records_deleted_by_id", "deleted_records", ["deleted_by_id"])
        op.create_index("ix_deleted_records_deleted_at", "deleted_records", ["deleted_at"])
        op.create_index("ix_deleted_records_entity", "deleted_records", ["entity_type", "entity_id"])
        op.create_index("ix_deleted_records_status", "deleted_records", ["is_restored", "deleted_at"])


def downgrade() -> None:
    """Drop deleted_records and added Super Admin control columns."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "deleted_records" in tables:
        existing_idx = {i["name"] for i in inspector.get_indexes("deleted_records")}
        for idx_name in (
            "ix_deleted_records_status",
            "ix_deleted_records_entity",
            "ix_deleted_records_deleted_at",
            "ix_deleted_records_deleted_by_id",
            "ix_deleted_records_owner_user_id",
            "ix_deleted_records_entity_id",
            "ix_deleted_records_entity_type",
        ):
            if idx_name in existing_idx:
                op.drop_index(idx_name, table_name="deleted_records")
        op.drop_table("deleted_records")

    if "audit_logs" in tables:
        existing_idx = {i["name"] for i in inspector.get_indexes("audit_logs")}
        for idx_name in (
            "ix_audit_logs_entry_hash",
            "ix_audit_logs_request_id",
            "ix_audit_logs_outcome",
        ):
            if idx_name in existing_idx:
                op.drop_index(idx_name, table_name="audit_logs")
        audit_cols = {c["name"] for c in inspector.get_columns("audit_logs")}
        for col_name in (
            "entry_hash",
            "prev_hash",
            "request_id",
            "outcome",
            "entity_label",
            "actor_role",
            "actor_name",
            "actor_email",
        ):
            if col_name in audit_cols:
                op.drop_column("audit_logs", col_name)

    if "users" in tables:
        user_cols = {c["name"] for c in inspector.get_columns("users")}
        for col_name in ("deleted_at", "token_version"):
            if col_name in user_cols:
                op.drop_column("users", col_name)
