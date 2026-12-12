"""PySide6 / PySide2 compatibility layer.

All UI modules should import Qt bindings from here instead of
importing PySide6 or PySide2 directly:

    from asset_manager.ui.qt_compat import QtWidgets, QtCore, QtGui

This module auto-detects which binding is available at runtime.
When running standalone (pip-installed PySide6) it uses real PySide6.
When running inside Houdini / Maya (PySide2 only) it transparently
uses PySide2 under the PySide6 namespace.
"""

from __future__ import annotations

import sys
from typing import Any

__all__ = ["QtWidgets", "QtCore", "QtGui", "QT_BINDING", "call_exec"]

# ── Detect available binding ──

QT_BINDING: str | None = None
for _candidate in ("PySide6", "PySide2"):
    try:
        __import__(f"{_candidate}.QtWidgets")
        QT_BINDING = _candidate
        break
    except ImportError:
        continue

if QT_BINDING is None:
    raise ImportError(
        "No Qt binding found. Install PySide6 or PySide2."
    )

# ── Import modules ──

if QT_BINDING == "PySide6":
    from PySide6 import QtWidgets, QtCore, QtGui, QtXml
elif QT_BINDING == "PySide2":
    from PySide2 import QtWidgets, QtCore, QtGui  # type: ignore[assignment]
    QtXml = None  # type: ignore[assignment]

# ── Version info for diagnostics ──

QT_VERSION: str = QtCore.qVersion()
"""Qt runtime version string, e.g. '6.5.0' or '5.15.2'."""

# ── Convenience re-exports ──

Qt = QtCore.Qt
"""Shorthand for QtCore.Qt (alignment flags, keyboard modifiers, etc.)."""

Signal = QtCore.Signal
Slot = QtCore.Slot
"""Type-checking friendly aliases."""


def call_exec(obj: Any, *args: Any) -> Any:
    """Run a modal ``exec`` on either binding.

    PySide6 renamed ``exec_()`` to ``exec()`` and kept no alias; PySide2 has
    only ``exec_()``. QMenu/QDialog/QApplication all follow the same rule, so
    one helper covers them. Measured the hard way: a context menu inside
    Houdini raised ``'PySide2.QtWidgets.QMenu' object has no attribute 'exec'``.
    """
    fn = getattr(obj, "exec", None) or getattr(obj, "exec_", None)
    if fn is None:
        raise AttributeError(
            f"{type(obj).__name__} has neither exec() nor exec_()"
        )
    return fn(*args)


def dump_binding_info() -> None:
    """Print binding info to stdout (useful for diagnostics)."""
    print(f"Qt binding  : {QT_BINDING}")
    print(f"Qt version  : {QT_VERSION}")
    print(f"Module path : {getattr(QtWidgets, '__file__', 'unknown')}")
