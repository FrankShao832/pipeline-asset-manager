"""`qt_compat.call_exec` — the one place PySide2 and PySide6 disagree.

PySide6 renamed ``exec_()`` to ``exec()`` and kept no alias; PySide2 has only
``exec_()``. A context menu opened inside Houdini raised
``'PySide2.QtWidgets.QMenu' object has no attribute 'exec'`` because the widget
called ``menu.exec()`` directly.

These tests use plain Python stand-ins on purpose: the point is *which method
name* gets resolved, and a real modal call would block the test run.
"""

from __future__ import annotations

import pytest

from asset_manager.ui.qt_compat import call_exec


class _Qt6Style:
    """PySide6 shape: only ``exec``."""

    def __init__(self) -> None:
        self.calls = []

    def exec(self, *args):
        self.calls.append(("exec", args))
        return "from-exec"


class _Qt5Style:
    """PySide2 shape: only ``exec_``."""

    def __init__(self) -> None:
        self.calls = []

    def exec_(self, *args):
        self.calls.append(("exec_", args))
        return "from-exec_"


class _Neither:
    pass


def test_pyside6_shape_uses_exec():
    obj = _Qt6Style()
    assert call_exec(obj, "pos") == "from-exec"
    assert obj.calls == [("exec", ("pos",))]


def test_pyside2_shape_uses_exec_underscore():
    obj = _Qt5Style()
    assert call_exec(obj, "pos") == "from-exec_"
    assert obj.calls == [("exec_", ("pos",))]


def test_no_exec_at_all_is_a_clear_error():
    with pytest.raises(AttributeError, match="neither exec"):
        call_exec(_Neither())
