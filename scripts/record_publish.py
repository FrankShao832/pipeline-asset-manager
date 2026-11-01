#!/usr/bin/env python
"""Record a published file into the Asset Manager DB (external recorder).

Runs with asset_manager's own env python (which has sqlalchemy/psycopg2), so a
DCC whose bundled python lacks those libs (e.g. Houdini) can still write the DB
by spawning this process from the publisher.

Usage:
    env/bin/python scripts/record_publish.py <file_path> [note]

Context via env: SHOW, SEQ, SHOT, DEPARTMENT (PIPELINE_DEPARTMENT accepted),
and DCC (PIPELINE_DCC accepted) for provenance. A missing DCC does not block
the record — it only leaves `assets.dcc_type` blank.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from asset_manager.core.services.db_asset_service import DatabaseAssetService  # noqa: E402


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: record_publish.py <file_path> [note]", file=sys.stderr)
        return 2
    file_path = sys.argv[1]
    note = sys.argv[2] if len(sys.argv) > 2 else ""

    show = os.getenv("SHOW", "")
    seq = os.getenv("SEQ", "")
    shot = os.getenv("SHOT", "")
    dept = os.getenv("PIPELINE_DEPARTMENT") or os.getenv("DEPARTMENT") or ""
    dcc = os.getenv("PIPELINE_DCC") or os.getenv("DCC") or ""

    if not all((show, seq, shot, dept)):
        print(f"missing context: SHOW={show} SEQ={seq} SHOT={shot} DEPARTMENT={dept}",
              file=sys.stderr)
        return 3
    if not os.path.isfile(file_path):
        print(f"file not found: {file_path}", file=sys.stderr)
        return 4

    svc = DatabaseAssetService()
    asset = svc.ensure_asset(show, seq, shot, dept, dcc=dcc)
    result = svc.add_version(
        asset_name=asset.name,
        file_path=file_path,
        created_by=os.getenv("USER", "artist"),
        publish_note=note,
    )
    version = getattr(result, "version_num", None) or getattr(result, "version", None) or result
    print(f"recorded {asset.name} v{version} <- {file_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
