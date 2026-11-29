"""Re-showing the window must reload it — the DCC keeps one window per session.

Measured in Houdini (2026-11-28, rehearsal): two publishes landed in
PostgreSQL (``re_test_001_fx`` v006 from the .hip, v007 from the USD cache) and
the Asset Manager window kept showing ``v005``. The ⟳ button *did* re-query —
this is the other half: the launcher (``y_asset_manager.py``) holds the window
in a module global and only calls ``show()`` when the menu item is clicked
again, so reopening the tool reloaded nothing at all.

These tests drive the real ``MainWindow`` (offscreen Qt, fake service) so the
contract "reload_data() re-reads the assets of the current shot" is pinned
somewhere a Houdini session is not needed to check it.
"""

from __future__ import annotations

import os
from types import SimpleNamespace

import pytest

# Must be set before anything imports a Qt binding.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6")


@pytest.fixture(scope="module")
def qapp():
    from asset_manager.ui.qt_compat import QtWidgets

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    yield app


class FakeService:
    """A shot with one asset whose version can be bumped between calls."""

    def __init__(self):
        self.version = "v005"
        self.get_assets_calls: list[str] = []

    # ── navigation ──
    def get_show_names(self):
        return ["Rehearsal01"]

    def get_sequence_names(self, show):
        return ["test"]

    def get_shots(self, show, seq):
        return [SimpleNamespace(name="re_test_001")]

    def search_shots(self, show, seq, text):
        return [s for s in self.get_shots(show, seq) if text.lower() in s.name.lower()]

    # ── browser ──
    def get_assets(self, shot):
        from asset_manager.ui.mock_data import AssetSummary

        self.get_assets_calls.append(shot)
        return [
            AssetSummary(
                name="re_test_001_fx",
                department="fx",
                version=self.version,
                status="pending",
                published_date="2026-11-28",
                publisher="frank",
                file_path="/dev/null",
                dcc="houdini",
            )
        ]

    def search_assets(self, shot, query):
        return self.get_assets(shot)

    def sort_assets(self, assets, key, reverse=False):
        return list(assets)

    def list_publishes(self, shot):
        """What the browser actually calls (one row per publish)."""
        return self.get_assets(shot)


@pytest.fixture()
def window(qapp, monkeypatch):
    import asset_manager.ui.main_window as mw
    from asset_manager.core.models.context import VFXContext

    service = FakeService()
    monkeypatch.setattr(mw, "create_asset_service", lambda *a, **kw: service)

    win = mw.MainWindow(
        context=VFXContext(
            show="Rehearsal01",
            sequence="test",
            shot="re_test_001",
        )
    )
    yield win, service
    win.close()


def _versions(win):
    return [row._asset.version for row in win.asset_browser._row_widgets]


def test_window_opens_on_the_current_version(window):
    win, service = window
    assert _versions(win) == ["v005"]
    assert service.get_assets_calls == ["re_test_001"]


def test_reload_data_picks_up_a_publish_made_while_open(window):
    """The whole point of reload_data(): rows are not frozen at open time."""
    win, service = window

    service.version = "v007"  # a publish happened in another process
    calls_before = len(service.get_assets_calls)

    win.reload_data()

    assert len(service.get_assets_calls) == calls_before + 1
    assert _versions(win) == ["v007"]


def test_reload_data_keeps_the_shot_the_user_is_looking_at(window):
    win, _ = window

    win.reload_data()

    assert win.project_nav.current_context() == (
        "Rehearsal01",
        "test",
        "re_test_001",
    )
