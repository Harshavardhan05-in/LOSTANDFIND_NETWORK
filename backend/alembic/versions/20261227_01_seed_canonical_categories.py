"""Seed the 10 canonical top-level FindNest item categories idempotently.

Revision ID: 20261227_01_seed_cats
Revises: 20261225_01_admin_control
Create Date: 2026-12-27 22:45:00.000000

Canonical definitions match frontend/src/lib/constants.ts verbatim.
Never modifies or deletes existing categories (such as General) or reports.
"""

from __future__ import annotations

import logging
import uuid

from alembic import op
import sqlalchemy as sa

logger = logging.getLogger("alembic.runtime.migration")

revision = "20261227_01_seed_cats"
down_revision = "20261225_01_admin_control"
branch_labels = None
depends_on = None


# Exact canonical top-level categories from frontend/src/lib/constants.ts
CANONICAL_CATEGORIES: tuple[dict[str, object], ...] = (
    {
        "id": uuid.UUID("00000000-0000-0000-0000-000000000001"),
        "slug": "electronics",
        "name": "Electronics",
        "icon": "Smartphone",
        "display_order": 1,
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-000000000002"),
        "slug": "bags-luggage",
        "name": "Bags & Luggage",
        "icon": "Briefcase",
        "display_order": 2,
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-000000000003"),
        "slug": "wallets-money",
        "name": "Wallets & Money",
        "icon": "Wallet",
        "display_order": 3,
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-000000000004"),
        "slug": "documents-ids",
        "name": "Documents & IDs",
        "icon": "FileText",
        "display_order": 4,
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-000000000005"),
        "slug": "jewellery-watches",
        "name": "Jewellery & Watches",
        "icon": "Watch",
        "display_order": 5,
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-000000000006"),
        "slug": "keys",
        "name": "Keys",
        "icon": "Key",
        "display_order": 6,
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-000000000007"),
        "slug": "clothing-accessories",
        "name": "Clothing & Accessories",
        "icon": "Shirt",
        "display_order": 7,
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-000000000008"),
        "slug": "books-stationery",
        "name": "Books & Stationery",
        "icon": "BookOpen",
        "display_order": 8,
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-000000000009"),
        "slug": "vehicles-accessories",
        "name": "Vehicles & Accessories",
        "icon": "Car",
        "display_order": 9,
    },
    {
        "id": uuid.UUID("00000000-0000-0000-0000-000000000010"),
        "slug": "other",
        "name": "Other / Miscellaneous",
        "icon": "Package",
        "display_order": 10,
    },
)


def _categories_table() -> sa.TableClause:
    return sa.table(
        "categories",
        sa.column("id", sa.Uuid()),
        sa.column("name", sa.String(length=100)),
        sa.column("slug", sa.String(length=120)),
        sa.column("icon", sa.String(length=100)),
        sa.column("parent_id", sa.Uuid()),
        sa.column("is_active", sa.Boolean()),
        sa.column("display_order", sa.Integer()),
    )


def _normalize_uuid(raw: object) -> uuid.UUID:
    return raw if isinstance(raw, uuid.UUID) else uuid.UUID(str(raw))


def upgrade() -> None:
    """Validate for conflicts and idempotently insert missing canonical categories."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    if "categories" not in tables:
        raise RuntimeError("Required table 'categories' does not exist; aborting category seed.")

    categories = _categories_table()
    existing_rows = bind.execute(
        sa.select(categories.c.id, categories.c.slug, categories.c.name)
    ).fetchall()

    by_slug: dict[str, tuple[uuid.UUID, str]] = {}
    by_id: dict[uuid.UUID, tuple[str, str]] = {}
    for row in existing_rows:
        row_id = _normalize_uuid(row[0])
        row_slug = str(row[1])
        row_name = str(row[2])
        by_slug[row_slug] = (row_id, row_name)
        by_id[row_id] = (row_slug, row_name)

    # Phase 1: detect ANY conflict before performing ANY insert.
    conflicts: list[str] = []
    to_insert: list[dict[str, object]] = []
    for entry in CANONICAL_CATEGORIES:
        cid: uuid.UUID = entry["id"]  # type: ignore[assignment]
        slug: str = entry["slug"]  # type: ignore[assignment]
        name: str = entry["name"]  # type: ignore[assignment]

        if slug in by_slug:
            existing_id, existing_name = by_slug[slug]
            if existing_id != cid or existing_name != name:
                conflicts.append(
                    f"Slug '{slug}' conflict: existing (id={existing_id}, name={existing_name!r}) "
                    f"!= canonical (id={cid}, name={name!r})"
                )
            continue

        if cid in by_id:
            existing_slug, existing_name = by_id[cid]
            conflicts.append(
                f"ID '{cid}' conflict: existing (slug={existing_slug!r}, name={existing_name!r}) "
                f"!= canonical (slug={slug!r}, name={name!r})"
            )
            continue

        to_insert.append(
            {
                "id": cid,
                "slug": slug,
                "name": name,
                "icon": entry["icon"],
                "parent_id": None,
                "is_active": True,
                "display_order": entry["display_order"],
            }
        )

    if conflicts:
        raise RuntimeError(
            "Canonical category seed aborted due to existing record conflict(s): "
            + "; ".join(conflicts)
        )

    # Phase 2: insert only missing canonical rows (leaves General & all existing rows untouched).
    if to_insert:
        bind.execute(sa.insert(categories), to_insert)


def downgrade() -> None:
    """Safely remove canonical categories ONLY if they have zero report or child references."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    if "categories" not in tables:
        return

    categories = _categories_table()
    has_reports = "reports" in tables
    report_cols = (
        {c["name"] for c in inspector.get_columns("reports")} if has_reports else set()
    )
    reports = sa.table(
        "reports",
        sa.column("category_id", sa.Uuid()),
        sa.column("subcategory_id", sa.Uuid()),
    )

    for entry in reversed(CANONICAL_CATEGORIES):
        cid: uuid.UUID = entry["id"]  # type: ignore[assignment]
        slug: str = entry["slug"]  # type: ignore[assignment]

        # Match BOTH id and slug so custom/non-canonical records are never removed.
        exists = bind.execute(
            sa.select(categories.c.id).where(
                categories.c.id == cid,
                categories.c.slug == slug,
            )
        ).first()
        if not exists:
            continue

        child_cnt = int(
            bind.execute(
                sa.select(sa.func.count())
                .select_from(categories)
                .where(categories.c.parent_id == cid)
            ).scalar()
            or 0
        )
        if child_cnt > 0:
            logger.warning(
                "Skipping downgrade deletion of category '%s' (%s): %d child category row(s) exist.",
                slug,
                cid,
                child_cnt,
            )
            continue

        report_ref_cnt = 0
        if has_reports and "category_id" in report_cols:
            if "subcategory_id" in report_cols:
                pred = sa.or_(reports.c.category_id == cid, reports.c.subcategory_id == cid)
            else:
                pred = reports.c.category_id == cid
            report_ref_cnt = int(
                bind.execute(
                    sa.select(sa.func.count()).select_from(reports).where(pred)
                ).scalar()
                or 0
            )
        if report_ref_cnt > 0:
            logger.warning(
                "Skipping downgrade deletion of category '%s' (%s): %d report row(s) reference it.",
                slug,
                cid,
                report_ref_cnt,
            )
            continue

        bind.execute(
            sa.delete(categories).where(
                categories.c.id == cid,
                categories.c.slug == slug,
            )
        )
