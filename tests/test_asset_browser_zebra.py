"""Zebra striping on the asset table (2026-11-29).

Two things matter and neither is "the colour looks nice": the stripe has to
follow the *visible* order (so sorting and the Latest-only filter re-stripe the
list instead of leaving bands attached to rows that moved), and selecting a row
must not eat it — deselecting has to bring the band back, otherwise the row the
artist just looked at turns into a hole in the pattern.
"""

from __future__ import annotations

import os

import pytest

# Must be set before anything imports a Qt binding.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6")

from asset_manager.ui.mock_data import AssetSummary, MockAssetService  # noqa: E402
from asset_manager.ui.widgets.asset_browser import AssetBrowserWidget  # noqa: E402
from asset_manager.ui.styles.theme import Color  # noqa: E402

SHOT = "cy_city_0010"


@pytest.fixture(scope="module")
def qapp():
    from asset_manager.ui.qt_compat import QtWidgets

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    yield app


@pytest.fixture
def browser(qapp):
    service = MockAssetService()
    widget = AssetBrowserWidget(service=service)
    widget.set_assets(service.list_publishes(SHOT))
    return widget


def _rows(widget):
    return widget._row_widgets


def test_every_other_visible_row_is_striped(browser):
    flags = [row._alternate for row in _rows(browser)]
    assert len(flags) >= 4
    assert flags == [bool(i % 2) for i in range(len(flags))]


def test_striped_rows_are_painted(browser):
    for row in _rows(browser):
        styled = row.styleSheet()
        if row._alternate:
            assert Color.ROW_STRIPE in styled
        else:
            assert Color.ROW_STRIPE not in styled
            assert "transparent" in styled


def test_selection_wins_and_the_stripe_comes_back(browser):
    striped = next(row for row in _rows(browser) if row._alternate)
    striped.set_selected(True)
    assert Color.SELECTED in striped.styleSheet()

    striped.set_selected(False)
    assert Color.ROW_STRIPE in striped.styleSheet()
    assert Color.SELECTED not in striped.styleSheet()


def test_stripes_follow_the_visible_order_after_sorting(browser):
    """Sort flips the list, so row 0 is a different asset — parity must re-run."""
    before = [(row._asset.name, row._asset.label, row._alternate)
              for row in _rows(browser)]
    browser._on_header_clicked("name")  # descending name
    after = [(row._asset.name, row._asset.label, row._alternate)
             for row in _rows(browser)]

    assert [a[:2] for a in after] != [b[:2] for b in before]  # order really moved
    assert [a[2] for a in after] == [bool(i % 2) for i in range(len(after))]


def test_latest_only_keeps_the_pattern_alternating(browser):
    browser.latest_only.setChecked(True)
    flags = [row._alternate for row in _rows(browser)]
    assert flags, "filter should still leave the newest rows"
    assert all(row._asset.is_latest for row in _rows(browser))
    assert flags == [bool(i % 2) for i in range(len(flags))]


def test_a_single_row_gets_no_stripe(qapp):
    service = MockAssetService()
    widget = AssetBrowserWidget(service=service)
    widget.set_assets([
        AssetSummary("one_fx", "fx", "v001", "published", "2026-01-01",
                     "frank", "/p/x.usd")
    ])
    assert [row._alternate for row in _rows(widget)] == [False]
