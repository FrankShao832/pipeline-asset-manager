"""Add `asset_versions.publish_type` / `.stream_version` and backfill them.

Why the columns: the browser shows one row per publish and labels it
``cache v003``. That label needs the stream and the number inside it, and
deriving both at render time (parsing every path on every repaint) would make
the path a second source of truth for identity.

Backfill rule lives in ``core.publish_stream.split_path``: the publisher's
``<dept>[/<dcc>]/<type>/v###/<file>`` wins; failing that the extension gives the
type and the last ``v###`` in the path gives the number.

Idempotent: only rows with a NULL ``publish_type`` are touched, so re-running
after new publishes is safe and fills the new rows only.

Rollback clears both columns. It does **not** drop them — a dropped column on a
live publish record is not something this script can restore, and an empty
column is harmless.
"""

from __future__ import annotations

from sqlalchemy import text

from asset_manager.core.publish_stream import split_path

TABLE = "asset_versions"
COLUMNS = {"publish_type": "varchar(20)", "stream_version": "integer"}


def _existing_columns(engine) -> set[str]:
    sql = text(
        "select column_name from information_schema.columns where table_name = :t"
    )
    with engine.begin() as conn:
        return {row[0] for row in conn.execute(sql, {"t": TABLE})}


def _null_rows(engine) -> list[tuple[int, str]]:
    """Rows still needing a backfill.

    On an unmigrated table there is no ``publish_type`` to filter on — every row
    is pending, and a WHERE clause naming the column would simply raise.
    """
    if "publish_type" in _existing_columns(engine):
        sql = text(f"select id, file_path from {TABLE} where publish_type is null")
    else:
        sql = text(f"select id, file_path from {TABLE}")
    with engine.begin() as conn:
        return [(row[0], row[1] or "") for row in conn.execute(sql)]


def state(engine) -> str:
    """Human-readable migration state, for the CLI and for `--status`."""
    columns = _existing_columns(engine)
    missing = [c for c in COLUMNS if c not in columns]
    if missing:
        return f"unmigrated (no column: {', '.join(missing)})"
    pending = len(_null_rows(engine))
    if pending:
        return f"backfill incomplete ({pending} rows null)"
    return "migrated"


def migrate(engine, dry_run: bool = False) -> dict:
    columns = _existing_columns(engine)
    added = [c for c in COLUMNS if c not in columns]
    pending = _null_rows(engine)
    plans = [(row_id, *split_path(path)) for row_id, path in pending]

    if dry_run:
        return {
            "added_columns": ",".join(added) or "(none)",
            "rows_to_backfill": len(plans),
            "unknown_type": sum(1 for _, kind, _ in plans if not kind),
            "unknown_version": sum(1 for _, _, ver in plans if not ver),
            "dry_run": True,
        }

    if added:
        with engine.begin() as conn:
            for column in added:
                conn.execute(
                    text(f"alter table {TABLE} add column if not exists "
                         f"{column} {COLUMNS[column]}")
                )

    updated = 0
    with engine.begin() as conn:
        for row_id, publish_type, stream_version in plans:
            conn.execute(
                text(
                    f"update {TABLE} set publish_type = :t, stream_version = :v "
                    "where id = :i"
                ),
                {"t": publish_type or None, "v": stream_version or None, "i": row_id},
            )
            updated += 1

    return {
        "added_columns": ",".join(added) or "(none)",
        "backfilled": updated,
        "unknown_type": sum(1 for _, kind, _ in plans if not kind),
        "unknown_version": sum(1 for _, _, ver in plans if not ver),
    }


def rollback(engine, dry_run: bool = False) -> dict:
    columns = _existing_columns(engine)
    present = [c for c in COLUMNS if c in columns]
    if not present:
        return {"cleared": 0, "columns": "(absent)"}
    sql = text(
        f"update {TABLE} set " + ", ".join(f"{c} = null" for c in present)
    )
    if dry_run:
        with engine.begin() as conn:
            count = conn.execute(text(f"select count(*) from {TABLE}")).scalar() or 0
        return {"would_clear": count, "columns": ",".join(present), "dry_run": True}
    with engine.begin() as conn:
        result = conn.execute(sql)
    return {"cleared": result.rowcount, "columns": ",".join(present)}
