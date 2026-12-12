"""The ⟳ button must refresh the asset rows, not just the show list.

Measured before the fix: with ``Rehearsal01 / test / re_test_001`` selected,
clicking ⟳ produced **zero** ``get_assets`` calls and left
``current_context()`` at ``(show, seq, None)`` — the shot selection was
silently dropped, so the browser kept showing the rows it had before the
publish.

These tests drive the real widget (offscreen Qt, fake service) because the bug
lived in the signal wiring, not in the data layer.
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
    """Just enough of the asset service for the navigation widget."""

    def __init__(self, trees: dict[str, dict[str, list[str]]]):
        self.trees = trees

    def get_show_names(self):
        return list(self.trees)

    def get_sequence_names(self, show):
        return list(self.trees.get(show, {}))

    def _shots(self, show, seq):
        names = self.trees.get(show, {}).get(seq, [])
        return [SimpleNamespace(name=n) for n in names]

    def get_shots(self, show, seq):
        return self._shots(show, seq)

    def search_shots(self, show, seq, text):
        return [s for s in self._shots(show, seq) if text.lower() in s.name.lower()]


def _nav(trees):
    from asset_manager.ui.widgets.project_nav import ProjectNavWidget

    return ProjectNavWidget(service=FakeService(trees))


def _select(nav, show, seq, shot):
    assert nav.select_show(show)
    assert nav.select_sequence(seq)
    assert nav.select_shot(shot)


def _shot_names(nav):
    return [item.shot_name for item in nav._shot_items]


def test_reload_keeps_context_and_re_emits_the_same_shot(qapp):
    """The emission is the whole point: it is what makes MainWindow re-query
    ``get_assets`` for the shot the user is looking at."""
    trees = {"Rehearsal01": {"test": ["re_test_001", "re_test_002"]}}
    nav = _nav(trees)
    _select(nav, "Rehearsal01", "test", "re_test_001")

    emitted = []
    nav.shot_selected.connect(lambda *args: emitted.append(args))

    trees["Rehearsal01"]["test"].append("re_test_003")  # a publish added a shot
    nav.reload()

    assert nav.current_context() == ("Rehearsal01", "test", "re_test_001")
    assert emitted == [("Rehearsal01", "test", "re_test_001")]
    assert _shot_names(nav) == ["re_test_001", "re_test_002", "re_test_003"]


def test_reload_falls_back_when_the_selected_shot_is_gone(qapp):
    """Rows must never keep pointing at a shot the database no longer has."""
    trees = {"Rehearsal01": {"test": ["re_test_001", "re_test_002"]}}
    nav = _nav(trees)
    _select(nav, "Rehearsal01", "test", "re_test_001")

    emitted = []
    nav.shot_selected.connect(lambda *args: emitted.append(args))

    trees["Rehearsal01"]["test"] = ["re_test_002"]
    nav.reload()

    assert nav.current_context() == ("Rehearsal01", "test", "re_test_002")
    assert emitted == [("Rehearsal01", "test", "re_test_002")]


def test_reload_without_a_selection_does_not_emit(qapp):
    """Nothing was selected, so nothing should be pulled into the browser."""
    trees = {"Rehearsal01": {"test": ["re_test_001"]}}
    nav = _nav(trees)
    assert nav.select_show("Rehearsal01")
    assert nav.select_sequence("test")

    emitted = []
    nav.shot_selected.connect(lambda *args: emitted.append(args))

    nav.reload()

    assert emitted == []
    assert nav.current_context() == ("Rehearsal01", "test", None)
    assert _shot_names(nav) == ["re_test_001"]


def test_reload_keeps_the_search_filter(qapp):
    """Reload is not a search reset — the user's filter survives it."""
    trees = {"Rehearsal01": {"test": ["re_test_001", "re_test_002"]}}
    nav = _nav(trees)
    _select(nav, "Rehearsal01", "test", "re_test_001")
    nav.search_input.setText("002")

    emitted = []
    nav.shot_selected.connect(lambda *args: emitted.append(args))

    nav.reload()

    assert nav.search_input.text() == "002"
    assert _shot_names(nav) == ["re_test_002"]
    # The selected shot is filtered out, so the visible one takes over.
    assert emitted == [("Rehearsal01", "test", "re_test_002")]
