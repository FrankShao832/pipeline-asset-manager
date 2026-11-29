"""Publish stream identity: (publish_type, stream_version) read off a file path.

An asset is a slot. A publish *stream* is (asset × publish_type) — the same fx
asset has a ``script`` stream and a ``cache`` stream. A stream version is the
number in that stream's directory, ``fx/cache/v003``. The number people say out
loud — "cache v003" — is a stream version: not the row id, and not the asset's
publish count (``asset_versions.version_num``, kept as an internal sequence).

Rows written before 2026-11-28 carry no type and no stream number, so both have
to be read from where the file sits. That is why this parser exists, and why it
lives in ``core`` (pure stdlib): the migration, the DB service and the mock all
call it, so the three cannot disagree about what "cache v003" means.
"""

from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import Iterable

SCRIPT_EXTENSIONS = frozenset({".hip", ".hiplc", ".hipnc", ".ma", ".mb", ".nk"})
CACHE_EXTENSIONS = frozenset(
    {".usd", ".usda", ".usdc", ".usdz", ".bgeo", ".sc", ".abc", ".vdb"}
)

# <...>/<dept>[/<dcc>]/<type>/v###/<file>  — the shape the publisher writes.
_STREAM_DIR = re.compile(r"(?:^|/)(script|cache)/v(\d{1,5})/")
# Any v### anywhere (seeded rows: /publish/show/seq/v001/x_v001.nk).
_ANY_VERSION = re.compile(r"(?:^|[^0-9A-Za-z])v(\d{1,5})(?![0-9])")


def split_path(path: str) -> tuple[str, int]:
    """``(publish_type, stream_version)`` for a publish file path.

    Type comes from the ``<type>/v###/`` directory when the publisher wrote the
    path, otherwise from the extension. Version falls back to the last ``v###``
    found anywhere in the path. Unknown stays ``("", 0)`` — the caller decides
    what to show, we never invent a number.
    """
    text = (path or "").replace("\\", "/")
    suffix = PurePosixPath(text).suffix.lower()
    if suffix in SCRIPT_EXTENSIONS:
        by_ext = "script"
    elif suffix in CACHE_EXTENSIONS:
        by_ext = "cache"
    else:
        by_ext = ""

    match = _STREAM_DIR.search(text)
    if match:
        return match.group(1), int(match.group(2))

    versions = _ANY_VERSION.findall(text)
    return by_ext, int(versions[-1]) if versions else 0


def label(publish_type: str, stream_version: int) -> str:
    """The on-screen version string: ``cache v003`` (the stream is the unit)."""
    if stream_version and publish_type:
        return f"{publish_type} v{stream_version:03d}"
    if stream_version:
        return f"v{stream_version:03d}"
    return "—"


def stream_rows(records: Iterable[dict]) -> list[dict]:
    """Collapse raw version records into one row per stream version.

    Each record needs ``file_path``, ``version_num``, ``status``,
    ``created_by``, ``created_at`` and optionally ``publish_type`` /
    ``stream_version`` (stored columns win; the path is the fallback).

    Two records can land on the same (type, version) — a re-publish of the same
    stream version. The newer row wins; the older one is not a second publish.
    ``is_latest`` marks the newest version *within its own stream*, which is why
    ``script v005`` and ``cache v003`` can both be latest at the same time.
    """
    merged: dict[tuple[str, int], dict] = {}
    for record in records:
        row = dict(record)
        publish_type = row.get("publish_type") or ""
        stream_version = row.get("stream_version") or 0
        if not publish_type or not stream_version:
            guess_type, guess_version = split_path(row.get("file_path", ""))
            publish_type = publish_type or guess_type
            stream_version = stream_version or guess_version
        row["publish_type"] = publish_type
        row["stream_version"] = stream_version
        key = (publish_type, stream_version)
        previous = merged.get(key)
        if previous is None or (row.get("version_num") or 0) >= (
            previous.get("version_num") or 0
        ):
            merged[key] = row

    rows = list(merged.values())
    newest: dict[str, int] = {}
    for row in rows:
        kind = row["publish_type"]
        newest[kind] = max(newest.get(kind, 0), row["stream_version"])
    for row in rows:
        row["is_latest"] = row["stream_version"] >= newest[row["publish_type"]]
    rows.sort(key=lambda r: (r["publish_type"], r["stream_version"]), reverse=True)
    return rows
