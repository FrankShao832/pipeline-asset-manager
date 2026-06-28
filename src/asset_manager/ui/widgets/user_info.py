"""User info bar — displayed at the top-left of the Asset Manager.

Shows the current logged-in user and their group/role.
Supports env-var override for launcher integration.

Display:

    User：frank [Admin]

Environment variables:
    AM_USER_NAME   — Override the detected username  (default: system login)
    AM_USER_GROUP  — User group/role                 (default: "Artist")
"""

from __future__ import annotations

import getpass
import os

from asset_manager.ui.qt_compat import QtWidgets
from asset_manager.ui.styles.theme import Color, FontSize


# ──────────────────────────────────────────────────────────────
# Supported groups
# ──────────────────────────────────────────────────────────────

VALID_GROUPS = {
    "admin", "pipeline", "supervisor", "lead",
    "artist", "td", "production",
}

DEFAULT_GROUP = "artist"

GROUP_DISPLAY_NAMES = {
    "admin":      "Admin",
    "pipeline":   "Pipeline",
    "supervisor": "Supervisor",
    "lead":       "Lead",
    "artist":     "Artist",
    "td":         "TD",
    "production": "Production",
}

# ── User → Default Group mapping ─────────────────────────────
# When AM_USER_GROUP is not set, map known users to their groups.
USER_GROUP_MAP: dict[str, str] = {
    "frank": "admin",
    "Frank": "admin",
}


# ──────────────────────────────────────────────────────────────
# Detection helpers (standalone for easy testing)
# ──────────────────────────────────────────────────────────────

def detect_username() -> str:
    """Detect current username — env var overrides system login."""
    return (os.getenv("AM_USER_NAME") or "").strip() or getpass.getuser()


def detect_group() -> str:
    """Detect user group — env var > user map > default."""
    raw = (os.getenv("AM_USER_GROUP") or "").strip().lower()
    if raw in VALID_GROUPS:
        return raw
    mapped = USER_GROUP_MAP.get(detect_username())
    if mapped in VALID_GROUPS:
        return mapped
    return DEFAULT_GROUP


def format_user_info() -> str:
    """Return the display string, e.g. ``User：frank [Admin]``."""
    username = detect_username()
    group_key = detect_group()
    group_label = GROUP_DISPLAY_NAMES.get(group_key, group_key.capitalize())
    return f"User：{username} [{group_label}]"


# ──────────────────────────────────────────────────────────────
# UserInfoBar Widget
# ──────────────────────────────────────────────────────────────


class UserInfoBar(QtWidgets.QWidget):
    """Single-line user info display at the top-left of the window."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)

        self._username = detect_username()
        self._group_key = detect_group()
        self._group_label = GROUP_DISPLAY_NAMES.get(
            self._group_key, self._group_key.capitalize()
        )

        self._build_ui()

    def _build_ui(self) -> None:
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._label = QtWidgets.QLabel(self._display_text())
        # padding: 4px 0 → matches search field QLineEdit's vertical padding
        # font-size: BODY(13px) → same as search field
        self._label.setStyleSheet(
            f"background: transparent;"
            f"color: {Color.TEXT_PRIMARY};"
            f"font-size: {FontSize.BODY};"
            f"padding: 4px 0;"
        )
        layout.addWidget(self._label)

    def _display_text(self) -> str:
        return f"User：{self._username} [{self._group_label}]"

    # ── Public API ───────────────────────────────────────────

    @property
    def username(self) -> str:
        return self._username

    @property
    def group(self) -> str:
        return self._group_label

    @property
    def group_key(self) -> str:
        """Raw group key (lowercase), useful for permission checks."""
        return self._group_key

    def update_user(self, username: str, group: str) -> None:
        """Programmatically update the displayed user info."""
        group_lower = group.lower()
        self._username = username
        self._group_key = group_lower if group_lower in VALID_GROUPS else DEFAULT_GROUP
        self._group_label = GROUP_DISPLAY_NAMES.get(
            self._group_key, self._group_key.capitalize()
        )
        self._label.setText(self._display_text())
