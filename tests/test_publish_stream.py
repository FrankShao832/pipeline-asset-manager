"""Publish stream identity: `cache v003` is (asset × type) + a number (2026-11-28).

The browser shows one row per publish, labelled with its stream. These tests pin
the parser that names that stream, the merge rule that keeps a re-publish from
looking like a second version, and the DB read that feeds the table.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from asset_manager.core.publish_stream import label, split_path, stream_rows
from asset_manager.dal.database import is_db_available

SHOT = "re_test_001"


@pytest.mark.parametrize(
    "path, expected",
    [
        ("/pub/Rehearsal01/test/re_test_001/fx/script/v005/x_v005.hip", ("script", 5)),
        ("/pub/Reel/test/re_test_001/fx/cache/v003/x_v003.usd", ("cache", 3)),
        # dept/dcc/type — the publisher's three-layer shape
        ("/pub/S/test/shot/fx/houdini/script/v001/shot_fx_v001.hip", ("script", 1)),
        # seeded rows have no type directory: extension + last v### win
        ("/publish/cyberpunk/city/v002/cy_city_0010_comp_v002.nk", ("script", 2)),
        ("/publish/cyberpunk/city/v001/cy_city_0010_lighting_v001.usd", ("cache", 1)),
        ("", ("", 0)),
        ("/pub/unknown.file", ("", 0)),
    ],
)
def test_split_path(path, expected):
    assert split_path(path) == expected


def test_label_names_the_stream():
    assert label("cache", 3) == "cache v003"
    assert label("script", 12) == "script v012"
    assert label("", 3) == "v003"
    assert label("", 0) == "—"


def test_republish_of_the_same_stream_version_is_one_row():
    rows = stream_rows([
        {"file_path": "/p/fx/cache/v003/x.usd", "version_num": 5,
         "status": "published", "created_by": "a", "created_at": None},
        {"file_path": "/p/fx/cache/v003/x.usd", "version_num": 9,
         "status": "published", "created_by": "b", "created_at": None},
    ])
    assert len(rows) == 1
    assert rows[0]["version_num"] == 9  # newest record wins


def test_latest_is_per_stream_not_per_asset():
    rows = stream_rows([
        {"file_path": "/p/fx/script/v005/x_v005.hip", "version_num": 8,
         "status": "published", "created_by": "", "created_at": None},
        {"file_path": "/p/fx/cache/v003/x_v003.usd", "version_num": 7,
         "status": "published", "created_by": "", "created_at": None},
    ])
    by_type = {r["publish_type"]: r for r in rows}
    assert by_type["script"]["is_latest"] is True
    assert by_type["cache"]["is_latest"] is True


def test_stored_columns_win_over_the_path():
    rows = stream_rows([
        {"file_path": "/odd/place/x.nk", "version_num": 1, "status": "published",
         "created_by": "", "created_at": None,
         "publish_type": "script", "stream_version": 4},
    ])
    assert (rows[0]["publish_type"], rows[0]["stream_version"]) == ("script", 4)
    assert rows[0]["is_latest"] is True


@pytest.fixture
def service():
    if not is_db_available():
        pytest.skip("asset_manager DB not reachable")
    from asset_manager.core.services.db_asset_service import DatabaseAssetService
    return DatabaseAssetService()


def test_list_publishes_splits_streams(service):
    rows = service.list_publishes(SHOT)
    assert rows, "re_test_001 should have publishes"
    labels = {(r.publish_type, r.stream_version) for r in rows}
    # The rehearsal shot carries both streams; this is the case that used to be
    # one row (the newest anything) and is now two.
    assert ("script", 5) in labels
    assert ("cache", 3) in labels
    for row in rows:
        if (row.publish_type, row.stream_version) == ("script", 5):
            assert row.is_latest is True
            assert row.label == "script v005"
        if (row.publish_type, row.stream_version) == ("cache", 3):
            assert row.is_latest is True
            assert row.label == "cache v003"


def test_list_publishes_orders_newest_first_within_a_stream(service):
    rows = [r for r in service.list_publishes(SHOT) if r.publish_type == "cache"]
    versions = [r.stream_version for r in rows]
    assert versions == sorted(versions, reverse=True)
    assert sum(1 for r in rows if r.is_latest) == 1


def test_list_publishes_counts_assets_and_publishes(service):
    rows = service.list_publishes(SHOT)
    assert len({r.name for r in rows}) == 2  # fx + comp
    assert len(rows) >= 9  # fx script v1-5, fx cache v1-3, comp script v1-2


def test_list_publishes_unknown_shot(service):
    assert service.list_publishes("ghost_0000") == []


def test_detail_answers_for_the_clicked_row_not_the_newest(service):
    """A cache row must not show the hip's path (measured in Houdini 2026-11-29).

    ``re_test_001_fx`` has two streams. ``get_asset_detail`` used to take the
    asset's newest row whatever was clicked, so selecting ``cache v003`` showed
    ``.../fx/script/v005/rehearsal_test01_v005.hip`` — a hip file under a cache
    label.
    """
    rows = service.list_publishes(SHOT)
    by_stream = {(r.publish_type, r.stream_version): r for r in rows}

    cache = service.get_asset_detail(by_stream[("cache", 3)])
    assert cache.file_path.endswith("re_test_001_fx_v003.usd")
    assert cache.current_version == "cache v003"

    script = service.get_asset_detail(by_stream[("script", 5)])
    assert script.file_path.endswith("rehearsal_test01_v005.hip")
    assert script.current_version == "script v005"


def test_detail_falls_back_to_the_newest_row_without_stream_info(service):
    rows = service.list_publishes(SHOT)
    bare = rows[0]
    # An old caller that never learned about streams: no type, no version.
    from dataclasses import replace
    anonymous = replace(bare, publish_type="", stream_version=0, file_path="")
    detail = service.get_asset_detail(anonymous)
    assert detail.file_path  # still answers something, never blank
