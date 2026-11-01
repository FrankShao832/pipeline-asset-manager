"""Migration: ``assets.asset_type`` → ``assets.department`` (2026-11-01).

Why this exists
---------------
``asset_type`` never held an asset *type* — every row held a department
(``comp`` / ``fx`` / ``lighting`` / ...). A column named after the wrong
concept is how a vocabulary quietly forks: the next person reads the schema
and adds a ``department`` column beside it, and now there are two truths.
So: rename the column, leave the data exactly where it is.

The department is the *data* axis (identity, ownership, approval, version
scope). ``dcc_type`` stays as-is: it is the *run* axis, provenance only.

Contract
--------
* Idempotent — running it twice is a no-op, never an error.
* Refuses to guess — if both old and new columns exist, it stops and asks
  for a human, because that state means someone already started splitting.
* Reversible — ``rollback()`` puts the name back; no row data is touched.

Usage (CLI wrapper: ``scripts/migrate_department.py``)::

    from asset_manager.dal.database import get_engine
    from asset_manager.dal.migrations.rename_department import migrate, rollback

    migrate(get_engine())
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

TABLE = "assets"
OLD_COLUMN = "asset_type"
NEW_COLUMN = "department"
OLD_INDEX = "idx_assets_type"
NEW_INDEX = "idx_assets_department"


def _require_sqlalchemy():
    """Import sqlalchemy lazily (this package must import without it)."""
    from sqlalchemy import inspect, text  # noqa: PLC0415

    return inspect, text


def _columns(engine) -> set[str]:
    inspect, _ = _require_sqlalchemy()
    insp = inspect(engine)
    if TABLE not in insp.get_table_names():
        raise RuntimeError(
            f"table '{TABLE}' not found — run init_db() before migrating"
        )
    return {c["name"] for c in insp.get_columns(TABLE)}


def _indexes(engine) -> set[str]:
    inspect, _ = _require_sqlalchemy()
    return {i["name"] for i in inspect(engine).get_indexes(TABLE)}


def _row_count(engine) -> int:
    _, text = _require_sqlalchemy()
    with engine.connect() as conn:
        return int(conn.execute(text(f"SELECT count(*) FROM {TABLE}")).scalar())


def state(engine) -> str:
    """Return one of ``pending`` / ``done`` / ``ambiguous`` / ``no-table``."""
    try:
        columns = _columns(engine)
    except RuntimeError:
        return "no-table"
    has_old = OLD_COLUMN in columns
    has_new = NEW_COLUMN in columns
    if has_new and has_old:
        return "ambiguous"
    if has_new:
        return "done"
    if has_old:
        return "pending"
    return "no-table"


def migrate(engine, dry_run: bool = False) -> dict:
    """Rename ``asset_type`` to ``department``. Idempotent.

    Returns a report dict: ``{"action": ..., "rows": N, "index": ...}``.
    """
    current = state(engine)
    report: dict = {"action": current, "table": TABLE}

    if current == "no-table":
        raise RuntimeError(f"table '{TABLE}' not found")
    if current == "done":
        report["action"] = "noop-already-migrated"
        report["rows"] = _row_count(engine)
        return report
    if current == "ambiguous":
        raise RuntimeError(
            f"both '{OLD_COLUMN}' and '{NEW_COLUMN}' exist on {TABLE} — "
            "refusing to guess; resolve by hand"
        )

    report["rows"] = _row_count(engine)

    if dry_run:
        report["action"] = "would-rename"
        return report

    _, text = _require_sqlalchemy()
    with engine.begin() as conn:
        conn.execute(
            text(
                f"ALTER TABLE {TABLE} "
                f"RENAME COLUMN {OLD_COLUMN} TO {NEW_COLUMN}"
            )
        )

    # PostgreSQL keeps the index name pointing at the old column name; renaming
    # it keeps `\d assets` readable. SQLite has no ALTER INDEX — skip there.
    report["index"] = "unchanged"
    if engine.dialect.name == "postgresql" and OLD_INDEX in _indexes(engine):
        with engine.begin() as conn:
            conn.execute(
                text(f"ALTER INDEX {OLD_INDEX} RENAME TO {NEW_INDEX}")
            )
        report["index"] = f"{OLD_INDEX} -> {NEW_INDEX}"

    # Post-conditions: the new column must exist and no row may be empty.
    columns = _columns(engine)
    if NEW_COLUMN not in columns or OLD_COLUMN in columns:
        raise RuntimeError(f"rename verification failed: columns={sorted(columns)}")

    _, text = _require_sqlalchemy()
    with engine.connect() as conn:
        blank = conn.execute(
            text(f"SELECT count(*) FROM {TABLE} WHERE {NEW_COLUMN} IS NULL")
        ).scalar()
    if blank:
        raise RuntimeError(f"{blank} row(s) have a NULL {NEW_COLUMN}")

    report["action"] = "renamed"
    report["rows"] = _row_count(engine)
    logger.info("migrated %s.%s -> %s (%s rows)",
                TABLE, OLD_COLUMN, NEW_COLUMN, report["rows"])
    return report


def rollback(engine, dry_run: bool = False) -> dict:
    """Undo the rename (``department`` → ``asset_type``). Data untouched."""
    current = state(engine)
    report: dict = {"action": current, "table": TABLE}

    if current != "done":
        # pending / ambiguous / no-table — nothing of ours to undo.
        report["action"] = f"noop-{current}"
        return report

    report["rows"] = _row_count(engine)
    if dry_run:
        report["action"] = "would-rollback"
        return report

    _, text = _require_sqlalchemy()
    with engine.begin() as conn:
        conn.execute(
            text(
                f"ALTER TABLE {TABLE} "
                f"RENAME COLUMN {NEW_COLUMN} TO {OLD_COLUMN}"
            )
        )

    report["index"] = "unchanged"
    if engine.dialect.name == "postgresql" and NEW_INDEX in _indexes(engine):
        with engine.begin() as conn:
            conn.execute(text(f"ALTER INDEX {NEW_INDEX} RENAME TO {OLD_INDEX}"))
        report["index"] = f"{NEW_INDEX} -> {OLD_INDEX}"

    report["action"] = "rolled-back"
    logger.info("rolled back %s.%s -> %s", TABLE, NEW_COLUMN, OLD_COLUMN)
    return report
