"""Tests for `dal.migrations.rename_department` (asset_type → department).

The migration ALTERs the live publish DB, so its contract is pinned here:
it must be idempotent, it must refuse to guess when the schema is in a
half-migrated state, and it must be reversible without touching a single
row value. SQLite is enough to prove the contract — the rename statement
is portable, and only the index rename is PostgreSQL-specific.
"""

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.pool import StaticPool

from asset_manager.dal.migrations.rename_department import (
    NEW_COLUMN,
    OLD_COLUMN,
    migrate,
    rollback,
    state,
)


def _legacy_engine():
    """An `assets` table shaped like the pre-2026-11-01 schema."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE TABLE assets ("
            " id INTEGER PRIMARY KEY,"
            " name VARCHAR(255) NOT NULL,"
            f" {OLD_COLUMN} VARCHAR(50) NOT NULL)"
        ))
        conn.execute(text(
            f"INSERT INTO assets (name, {OLD_COLUMN}) "
            "VALUES ('cy_city_0010_comp', 'comp'), ('cy_city_0010_fx', 'fx')"
        ))
    return engine


def _columns(engine) -> set[str]:
    return {c["name"] for c in inspect(engine).get_columns("assets")}


def _values(engine, column: str) -> list[str]:
    with engine.connect() as conn:
        rows = conn.execute(
            text(f"SELECT {column} FROM assets ORDER BY id")
        ).fetchall()
    return [r[0] for r in rows]


# ---------------------------------------------------------------------------
# State detection
# ---------------------------------------------------------------------------


def test_state_pending_on_legacy_schema():
    engine = _legacy_engine()
    assert state(engine) == "pending"


def test_state_done_on_migrated_schema():
    engine = _legacy_engine()
    migrate(engine)
    assert state(engine) == "done"


def test_state_no_table_when_missing():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    assert state(engine) == "no-table"


# ---------------------------------------------------------------------------
# migrate()
# ---------------------------------------------------------------------------


def test_migrate_renames_column_and_preserves_rows():
    engine = _legacy_engine()
    report = migrate(engine)

    assert report["action"] == "renamed"
    assert report["rows"] == 2
    assert NEW_COLUMN in _columns(engine)
    assert OLD_COLUMN not in _columns(engine)
    # Values stay put — this is a rename, not a rewrite.
    assert _values(engine, "name") == [
        "cy_city_0010_comp", "cy_city_0010_fx",
    ]
    assert _values(engine, NEW_COLUMN) == ["comp", "fx"]


def test_migrate_is_idempotent():
    engine = _legacy_engine()
    migrate(engine)
    again = migrate(engine)

    assert again["action"] == "noop-already-migrated"
    assert again["rows"] == 2
    assert _values(engine, NEW_COLUMN) == ["comp", "fx"]


def test_dry_run_touches_nothing():
    engine = _legacy_engine()
    report = migrate(engine, dry_run=True)

    assert report["action"] == "would-rename"
    assert OLD_COLUMN in _columns(engine)
    assert NEW_COLUMN not in _columns(engine)


def test_migrate_refuses_ambiguous_schema():
    """Both columns present means someone already started splitting the
    concept — a script must not pick a winner."""
    engine = _legacy_engine()
    with engine.begin() as conn:
        conn.execute(text(
            f"ALTER TABLE assets ADD COLUMN {NEW_COLUMN} VARCHAR(50)"
        ))

    assert state(engine) == "ambiguous"
    with pytest.raises(RuntimeError, match="refusing to guess"):
        migrate(engine)
    # Still untouched.
    assert OLD_COLUMN in _columns(engine)


# ---------------------------------------------------------------------------
# rollback()
# ---------------------------------------------------------------------------


def test_rollback_restores_old_name():
    engine = _legacy_engine()
    migrate(engine)

    report = rollback(engine)
    assert report["action"] == "rolled-back"
    assert OLD_COLUMN in _columns(engine)
    assert NEW_COLUMN not in _columns(engine)
    assert _values(engine, OLD_COLUMN) == ["comp", "fx"]


def test_rollback_on_unmigrated_schema_is_noop():
    engine = _legacy_engine()
    report = rollback(engine)

    assert report["action"] == "noop-pending"
    assert OLD_COLUMN in _columns(engine)


def test_round_trip_is_stable():
    engine = _legacy_engine()
    for _ in range(3):
        migrate(engine)
        rollback(engine)
    assert _values(engine, OLD_COLUMN) == ["comp", "fx"]


# ---------------------------------------------------------------------------
# Model / migration agreement
# ---------------------------------------------------------------------------


def test_models_create_the_migrated_shape(db):
    """The ORM must build exactly what the migration produces — otherwise a
    fresh DB and a migrated DB would differ in column name."""
    columns = _columns(db._engine)
    assert NEW_COLUMN in columns
    assert OLD_COLUMN not in columns
    assert state(db._engine) == "done"
