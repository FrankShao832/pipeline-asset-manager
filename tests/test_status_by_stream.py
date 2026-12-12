"""Changing a publish's status must hit *that* publish (2026-11-29).

Right-click → Approve on a two-stream asset looked like it worked — the row
repainted — and then a reload brought the old status back, because
``update_asset_status`` interpreted ``v003`` as the asset's internal publish
sequence (``version_num``). On ``re_test_001_fx`` that row is the *cache's*
``v001``: the click approved something the user never selected, and the row they
did select was never written.

So the entry point now takes the stream: ``publish_type`` + ``stream_version``.
A bare ``v003`` is only accepted when exactly one stream has that number.
"""

from __future__ import annotations

import os

import pytest

# Must be set before anything imports a Qt binding.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6")

from asset_manager.core.services.db_asset_service import DatabaseAssetService

SHOW = "CyberPunk"
SEQ = "seq010_city"
SHOT = "cp_city_0010"
STREAM_ROOT = f"/pub/{SHOW}/{SEQ}/{SHOT}/fx"


@pytest.fixture
def seeded(db):
    """One asset, two streams, script one version ahead of cache."""
    svc = DatabaseAssetService()
    asset = svc.ensure_asset(SHOW, SEQ, SHOT, "fx")
    svc.add_version(asset.name, f"{STREAM_ROOT}/script/v001/x_v001.hip", "frank")
    svc.add_version(asset.name, f"{STREAM_ROOT}/cache/v001/x_v001.usd", "frank")
    svc.add_version(asset.name, f"{STREAM_ROOT}/script/v002/x_v002.hip", "frank")
    return svc, asset


def _rows(svc):
    return {(r.publish_type, r.stream_version): r for r in svc.list_publishes(SHOT)}


def test_approving_one_stream_leaves_the_other_alone(seeded):
    svc, asset = seeded

    svc.update_asset_status(asset.name, "cache v001", "approved",
                            publish_type="cache", stream_version=1)

    rows = _rows(svc)
    assert rows[("cache", 1)].status == "approved"
    assert rows[("script", 1)].status == "pending"
    assert rows[("script", 2)].status == "pending"


def test_the_change_survives_a_reread(seeded):
    """The reload in the bug report is just a second query — so is this."""
    svc, asset = seeded
    svc.update_asset_status(asset.name, "script v002", "approved",
                            publish_type="script", stream_version=2)

    fresh = DatabaseAssetService().list_publishes(SHOT)
    script_two = next(r for r in fresh
                      if (r.publish_type, r.stream_version) == ("script", 2))
    assert script_two.status == "approved"
    # ...and the row that would have been written before the fix is untouched.
    assert next(r for r in fresh
                if (r.publish_type, r.stream_version) == ("cache", 1)).status == "pending"


def test_detail_follows_the_same_row(seeded):
    svc, asset = seeded
    svc.update_asset_status(asset.name, "cache v001", "deprecated",
                            publish_type="cache", stream_version=1)

    detail = svc.get_asset_detail(_rows(svc)[("cache", 1)])

    assert detail.status == "deprecated"
    assert detail.current_version == "cache v001"


def test_a_bare_number_is_refused_when_two_streams_share_it(seeded):
    svc, asset = seeded

    with pytest.raises(ValueError, match="ambiguous"):
        svc.update_asset_status(asset.name, "v001", "approved")


def test_a_bare_number_still_works_for_a_single_stream(db):
    svc = DatabaseAssetService()
    asset = svc.ensure_asset(SHOW, SEQ, SHOT, "fx")
    svc.add_version(asset.name, f"{STREAM_ROOT}/script/v001/x_v001.hip", "frank")

    svc.update_asset_status(asset.name, "v001", "approved")

    assert _rows(svc)[("script", 1)].status == "approved"


def test_unknown_stream_is_an_error_not_a_silent_noop(seeded):
    svc, asset = seeded

    with pytest.raises(ValueError, match="not found"):
        svc.update_asset_status(asset.name, "cache v009", "approved",
                                publish_type="cache", stream_version=9)


# ── The UI half of the bug report: the detail pane must follow the row ──────

def test_detail_follows_the_row_after_a_status_change(qapp):
    """Right-click → Approve used to repaint the row and leave the pane stale."""
    from asset_manager.ui.mock_data import MockAssetService
    from asset_manager.ui.widgets.asset_browser import AssetBrowserWidget
    from asset_manager.ui.widgets.asset_detail import AssetDetailWidget

    service = MockAssetService()
    rows = service.list_publishes("cy_city_0010")
    browser = AssetBrowserWidget(service=service)
    detail = AssetDetailWidget(service=service)
    browser.asset_selected.connect(detail.show_asset)
    browser.set_assets(rows)

    target = rows[0]
    before = target.status
    try:
        browser._on_change_status(target, "approved")
        assert detail._fields["status"].text() == "Approved"
        # and a re-read agrees — this is the ⟳ that used to bring it back
        reread = {r.file_path: r for r in service.list_publishes("cy_city_0010")}
        assert reread[target.file_path].status == "approved"
    finally:
        service.update_asset_status(target.name, target.label, before,
                                    publish_type=target.publish_type,
                                    stream_version=target.stream_version)


@pytest.fixture(scope="module")
def qapp():
    from asset_manager.ui.qt_compat import QtWidgets

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    yield app
