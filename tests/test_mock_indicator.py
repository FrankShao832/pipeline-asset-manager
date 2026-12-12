"""A silent fallback to mock data looks exactly like a working database.

The DB probe has to swallow its exception — a broken database must not stop the
window from opening — so the window itself has to say which one it is.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6")


@pytest.fixture(scope="module")
def qapp():
    from asset_manager.ui.qt_compat import QtWidgets

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    yield app


class _NotMockService:
    """Behaves like the mock service but is not an instance of it."""

    def __init__(self):
        from asset_manager.ui.mock_data import MockAssetService

        self._impl = MockAssetService()

    def __getattr__(self, name):
        return getattr(self._impl, name)


def _window(monkeypatch, service, reason=None):
    import asset_manager.ui.main_window as mw
    from asset_manager.dal import database

    monkeypatch.setattr(mw, "create_asset_service",
                        lambda prefer_db=True: service)
    monkeypatch.setattr(database, "LAST_UNAVAILABLE_REASON", reason,
                        raising=False)
    return mw.MainWindow()


def test_mock_fallback_is_announced(qapp, monkeypatch):
    from asset_manager.ui.mock_data import MockAssetService

    reason = "sqlalchemy is not installed in this Python — see docs/maya.md"
    win = _window(monkeypatch, MockAssetService(), reason)

    assert "mock data" in win.windowTitle()
    assert win.data_source_label.isVisibleTo(win)
    assert win.data_source_label.text().startswith("MOCK DATA — ")
    assert win.data_source_label.toolTip() == reason


def test_unknown_reason_still_produces_a_marker(qapp, monkeypatch):
    from asset_manager.ui.mock_data import MockAssetService

    win = _window(monkeypatch, MockAssetService(), None)

    assert win._mock_reason == "database unreachable"
    assert "MOCK DATA" in win.data_source_label.text()


def test_long_reason_is_truncated_but_kept_in_the_tooltip(qapp, monkeypatch):
    from asset_manager.ui.mock_data import MockAssetService

    reason = "OperationalError: " + "x" * 300
    win = _window(monkeypatch, MockAssetService(), reason)

    assert len(win.data_source_label.text()) <= 110
    assert win.data_source_label.toolTip() == reason


def test_real_service_shows_no_marker(qapp, monkeypatch):
    win = _window(monkeypatch, _NotMockService())

    assert win._mock_reason is None
    assert not win.data_source_label.isVisibleTo(win)
    assert "mock data" not in win.windowTitle()
