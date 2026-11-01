#!/usr/bin/env python
"""Rename `assets.asset_type` → `assets.department` (and undo it).

Usage:
    env/bin/python scripts/migrate_department.py --status
    env/bin/python scripts/migrate_department.py --dry-run
    env/bin/python scripts/migrate_department.py
    env/bin/python scripts/migrate_department.py --rollback

By default the live DB is dumped to `plan/` before any ALTER, because the
rename touches real publish records. Pass --no-backup only if you already
have a dump you trust.

Exit codes:
    0  success (including "already migrated" — the operation is idempotent)
    1  refused / failed (schema in a state the migration will not guess at)
    2  bad usage
"""

import argparse
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from asset_manager.dal.database import (  # noqa: E402
    DB_HOST, DB_NAME, DB_PORT, DB_USER, get_engine,
)
from asset_manager.dal.migrations.rename_department import (  # noqa: E402
    migrate, rollback, state,
)

BACKUP_DIR = ROOT / "plan"


def _backup() -> Path | None:
    pg_dump = shutil.which("pg_dump")
    if not pg_dump:
        return None
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = BACKUP_DIR / f"db_{DB_NAME}_{stamp}_pre_department.sql"
    env = os.environ.copy()
    env["PGPASSWORD"] = os.getenv("AM_DB_PASSWORD", "")
    subprocess.run(
        [pg_dump, "-h", DB_HOST, "-p", DB_PORT, "-U", DB_USER,
         "-d", DB_NAME, "-f", str(out)],
        check=True, env=env,
    )
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--status", action="store_true",
                    help="report schema state and exit")
    ap.add_argument("--dry-run", action="store_true",
                    help="report what would change, touch nothing")
    ap.add_argument("--rollback", action="store_true",
                    help="rename department back to asset_type")
    ap.add_argument("--no-backup", action="store_true",
                    help="skip the pg_dump safety copy")
    args = ap.parse_args()

    engine = get_engine()

    if args.status:
        print(f"db={DB_NAME} state={state(engine)}")
        return 0

    writing = not args.dry_run
    if writing and not args.no_backup:
        try:
            dump = _backup()
        except subprocess.CalledProcessError as exc:
            print(f"backup failed ({exc}); aborting — pass --no-backup to override",
                  file=sys.stderr)
            return 1
        if dump is None:
            print("pg_dump not found; aborting — pass --no-backup to override",
                  file=sys.stderr)
            return 1
        print(f"backup: {dump}")

    try:
        report = (rollback if args.rollback else migrate)(engine, dry_run=args.dry_run)
    except RuntimeError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1

    for key, value in report.items():
        print(f"{key}={value}")
    print(f"state={state(engine)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
