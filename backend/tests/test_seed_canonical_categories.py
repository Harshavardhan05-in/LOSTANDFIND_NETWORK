"""
Tests for Alembic data migration 20261227_01_seed_cats (canonical categories).

Covers:
1. Fresh seeding of all 10 canonical categories matching frontend/src/lib/constants.ts verbatim.
2. Preservation of existing General category (30e56d1d-c7ac-4474-b5b1-9f76977bb1d2) and linked reports.
3. Idempotent re-execution (zero duplicates, zero mutations).
4. Conflict detection (different ID for canonical slug, different name for canonical slug,
   different slug for canonical ID) aborts cleanly without partial writes.
5. Safe downgrade: preserves General and any canonical category referenced by reports.category_id,
   reports.subcategory_id, or child categories.parent_id; removes only unreferenced canonical rows.
"""

from __future__ import annotations

import importlib.util
import uuid
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

GENERAL_ID = uuid.UUID("30e56d1d-c7ac-4474-b5b1-9f76977bb1d2")


def _load_seed_migration():
    mig_path = (
        Path(__file__).resolve().parent.parent
        / "alembic"
        / "versions"
        / "20261227_01_seed_canonical_categories.py"
    )
    spec = importlib.util.spec_from_file_location("seed_cats_mig", mig_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _create_disposable_engine(tmp_path: Path, name: str = "cats.db"):
    db_file = tmp_path / name
    engine = sa.create_engine(f"sqlite:///{db_file.as_posix()}")
    meta = sa.MetaData()
    sa.Table(
        "categories",
        meta,
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("slug", sa.String(120), unique=True, nullable=False),
        sa.Column("icon", sa.String(100), nullable=True),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
    )
    sa.Table(
        "reports",
        meta,
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("subcategory_id", sa.Uuid(), nullable=True),
    )
    meta.create_all(engine)
    return engine, meta


def _run_op(conn, fn):
    ctx = MigrationContext.configure(conn)
    with Operations.context(ctx):
        fn()


def test_seed_preserves_general_and_is_idempotent(tmp_path: Path):
    mig = _load_seed_migration()
    engine, meta = _create_disposable_engine(tmp_path, "idempotent.db")
    cats = meta.tables["categories"]
    reports = meta.tables["reports"]
    existing_report_id = uuid.uuid4()

    with engine.begin() as conn:
        conn.execute(
            sa.insert(cats).values(
                id=GENERAL_ID,
                name="General",
                slug="general",
                icon="Package",
                parent_id=None,
                is_active=True,
                display_order=0,
            )
        )
        conn.execute(
            sa.insert(reports).values(id=existing_report_id, category_id=GENERAL_ID, subcategory_id=None)
        )

    # First upgrade inserts all 10 canonical categories
    with engine.begin() as conn:
        _run_op(conn, mig.upgrade)

    # Second upgrade is a complete no-op (idempotent)
    with engine.begin() as conn:
        _run_op(conn, mig.upgrade)

    with engine.connect() as conn:
        rows = conn.execute(
            sa.select(cats.c.id, cats.c.slug, cats.c.name, cats.c.icon, cats.c.parent_id, cats.c.is_active, cats.c.display_order)
        ).fetchall()
        rep_cat = conn.execute(
            sa.select(reports.c.category_id).where(reports.c.id == existing_report_id)
        ).scalar_one()

    assert len(rows) == 11
    by_slug = {r[1]: r for r in rows}
    assert by_slug["general"][0] == GENERAL_ID
    assert by_slug["general"][2] == "General"
    assert rep_cat == GENERAL_ID

    for entry in mig.CANONICAL_CATEGORIES:
        r = by_slug[entry["slug"]]
        assert r[0] == entry["id"]
        assert r[2] == entry["name"]
        assert r[3] == entry["icon"]
        assert r[4] is None
        assert r[5] is True
        assert r[6] == entry["display_order"]

    engine.dispose()


@pytest.mark.parametrize(
    "bad_row, expected_msg",
    [
        (
            {
                "id": uuid.uuid4(),
                "slug": "wallets-money",
                "name": "Wallets & Money",
            },
            "Slug 'wallets-money' conflict",
        ),
        (
            {
                "id": uuid.UUID("00000000-0000-0000-0000-000000000003"),
                "slug": "wallets-money",
                "name": "Different Name",
            },
            "Slug 'wallets-money' conflict",
        ),
        (
            {
                "id": uuid.UUID("00000000-0000-0000-0000-000000000003"),
                "slug": "custom-other-slug",
                "name": "Wallets & Money",
            },
            "ID '00000000-0000-0000-0000-000000000003' conflict",
        ),
    ],
)
def test_seed_aborts_on_conflicts_without_overwriting_or_partial_insert(
    tmp_path: Path, bad_row: dict, expected_msg: str
):
    mig = _load_seed_migration()
    engine, meta = _create_disposable_engine(tmp_path, f"conflict_{uuid.uuid4().hex[:6]}.db")
    cats = meta.tables["categories"]

    with engine.begin() as conn:
        conn.execute(
            sa.insert(cats).values(
                id=bad_row["id"],
                slug=bad_row["slug"],
                name=bad_row["name"],
                icon="Wallet",
                parent_id=None,
                is_active=True,
                display_order=0,
            )
        )

    with pytest.raises(RuntimeError, match=expected_msg):
        with engine.begin() as conn:
            _run_op(conn, mig.upgrade)

    # Transaction rolled back: only the original conflicting row exists unchanged
    with engine.connect() as conn:
        rows = conn.execute(sa.select(cats.c.id, cats.c.slug, cats.c.name)).fetchall()
    assert len(rows) == 1
    assert rows[0][0] == bad_row["id"]
    assert rows[0][1] == bad_row["slug"]
    assert rows[0][2] == bad_row["name"]

    engine.dispose()


def test_safe_downgrade_preserves_general_and_referenced_categories(tmp_path: Path):
    mig = _load_seed_migration()
    engine, meta = _create_disposable_engine(tmp_path, "downgrade.db")
    cats = meta.tables["categories"]
    reports = meta.tables["reports"]

    elec_id = uuid.UUID("00000000-0000-0000-0000-000000000001")
    bags_id = uuid.UUID("00000000-0000-0000-0000-000000000002")
    wallets_id = uuid.UUID("00000000-0000-0000-0000-000000000003")

    with engine.begin() as conn:
        conn.execute(
            sa.insert(cats).values(
                id=GENERAL_ID,
                name="General",
                slug="general",
                icon="Package",
                parent_id=None,
                is_active=True,
                display_order=0,
            )
        )
        _run_op(conn, mig.upgrade)
        # Reference electronics via reports.category_id
        conn.execute(
            sa.insert(reports).values(id=uuid.uuid4(), category_id=elec_id, subcategory_id=None)
        )
        # Reference bags-luggage via reports.subcategory_id
        conn.execute(
            sa.insert(reports).values(id=uuid.uuid4(), category_id=GENERAL_ID, subcategory_id=bags_id)
        )
        # Reference wallets-money via child category parent_id
        conn.execute(
            sa.insert(cats).values(
                id=uuid.uuid4(),
                name="Leather Wallets",
                slug="leather-wallets",
                icon="Wallet",
                parent_id=wallets_id,
                is_active=True,
                display_order=1,
            )
        )

    with engine.begin() as conn:
        _run_op(conn, mig.downgrade)

    with engine.connect() as conn:
        remaining = {r[0] for r in conn.execute(sa.select(cats.c.slug)).fetchall()}

    assert remaining == {
        "general",
        "electronics",
        "bags-luggage",
        "wallets-money",
        "leather-wallets",
    }

    engine.dispose()
