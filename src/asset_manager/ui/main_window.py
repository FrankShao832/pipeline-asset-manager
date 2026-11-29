"""Asset Manager — Main Window.

Layout:

    ┌───────────────────────────────────┬──────────────────────────────┐
    │  LEFT PANEL                       │  RIGHT PANEL                 │
    │  ───────────────────────          │  [Show ▼] › [Seq ▼]        │
    │  [Search Assets...]              │  [Search Shots...]           │
    │  Dept│Who│Date│Status│Name│Ver   │  ────────────────────────    │
    │  ─────────────────────────────    │  shot_0010                   │
    │  comp │ frank│06-20│Pub│...│     │  shot_0020                   │
    │  ...                              │  ...                         │
    │  ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─     │                              │
    │  Asset Detail                     │                              │
    │  Name • Path • Notes • Feedback   │                              │
    └───────────────────────────────────┴──────────────────────────────┘

Context auto-detection:
    On startup, reads VFXContext from environment variables (set by launcher).
    If valid, auto-selects show → sequence → shot and loads first shot's assets.

Usage:
    # Standalone (development)
    python main.py

    # Inside DCC with env var context
    SHOW=CyberPunk SEQ=seq001_city SHOT=cy_city_0010 python main.py
"""

from __future__ import annotations

import sys

from asset_manager.ui.qt_compat import QtWidgets, Qt, call_exec
from asset_manager import __version__
from asset_manager.core.models.context import VFXContext
from asset_manager.core.services import create_asset_service
from asset_manager.ui.widgets.project_nav import ProjectNavWidget
from asset_manager.ui.widgets.asset_browser import AssetBrowserWidget
from asset_manager.ui.widgets.asset_detail import AssetDetailWidget
from asset_manager.ui.widgets.user_info import UserInfoBar
from asset_manager.ui.styles.theme import Color, master_stylesheet


# ──────────────────────────────────────────────────────────────
# Main Window
# ──────────────────────────────────────────────────────────────


# ──────────────────────────────────────────────────────────────
# Host DCC resolution
# ──────────────────────────────────────────────────────────────

_HOST_RESOLVED = False


def resolve_host_plugin():
    """Return the plugin for the DCC that hosts this window, or None.

    ``auto_register()`` only instantiates plugins whose ``is_available()``
    returns True (it imports the DCC API inside that check), so calling it from
    a standalone process costs three failed imports and nothing else. It is
    done once per process: the window can be opened several times inside one
    Maya session and must not re-register on each open.
    """
    global _HOST_RESOLVED
    try:
        from asset_manager.plugins.registry import PluginRegistry
    except Exception:  # noqa: BLE001 - a broken plugin package must not kill the window
        return None

    if not _HOST_RESOLVED:
        _HOST_RESOLVED = True
        try:
            PluginRegistry.auto_register()
        except Exception:  # noqa: BLE001 - a broken DCC must not kill the window
            return None

    return PluginRegistry.get_current()


class MainWindow(QtWidgets.QMainWindow):
    """Asset Manager main application window."""

    def __init__(self, parent: QtWidgets.QWidget | None = None,
                 context: VFXContext | None = None) -> None:
        super().__init__(parent)

        self._service = create_asset_service(prefer_db=True)
        self._context = context or VFXContext.from_env()

        self._build_ui()
        self._connect_signals()

        # Which application are we living inside? None = standalone.
        self._plugin = resolve_host_plugin()
        if self._plugin is not None:
            self.asset_browser.set_plugin(self._plugin)

        self._announce_data_source()

        # Auto-select context on startup
        if self._context.is_valid:
            self._apply_context()

    # ── UI Construction ──────────────────────────────────────

    def _build_ui(self) -> None:
        """Build the user interface."""
        self.setWindowTitle(f"Asset Manager v{__version__}")
        self.resize(1400, 800)
        self.setMinimumSize(1000, 600)

        # Central widget
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        main_layout = QtWidgets.QHBoxLayout(central)
        main_layout.setContentsMargins(8, 0, 0, 0)
        main_layout.setSpacing(1)

        # ── Left Panel: Asset Browser (top) + Detail (bottom) ──
        self.left_panel = QtWidgets.QWidget()
        left_layout = QtWidgets.QVBoxLayout(self.left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)

        self.left_splitter = QtWidgets.QSplitter(Qt.Vertical)

        self.asset_browser = AssetBrowserWidget(
            service=self._service,
            user_info_bar=UserInfoBar(),
        )
        self.asset_detail = AssetDetailWidget(service=self._service)

        self.left_splitter.addWidget(self.asset_browser)
        self.left_splitter.addWidget(self.asset_detail)
        self.left_splitter.setStretchFactor(0, 3)
        self.left_splitter.setStretchFactor(1, 1)

        left_layout.addWidget(self.left_splitter)
        main_layout.addWidget(self.left_panel, stretch=3)

        # ── Right Panel: Project Navigation ──────────────────
        self.project_nav = ProjectNavWidget(service=self._service)
        main_layout.addWidget(self.project_nav)

        # ── Status Bar ───────────────────────────────────────
        sb = self.statusBar()
        sb.setFixedHeight(30)
        sb.setStyleSheet(
            f"QStatusBar {{ background-color: {Color.SURFACE}; border: none; }}"
        )

        self.status_label = QtWidgets.QLabel(
            f"Standalone  |  {self._context}"
        )
        self.status_label.setStyleSheet(
            f"background: transparent; color: {Color.TEXT_MUTED}; "
            f"padding: 4px 0 4px 10px;"
        )
        sb.addWidget(self.status_label)

        # Persistent, non-overwritten marker: the transient status line is
        # repurposed on every selection, so "you are looking at fake rows"
        # needs its own place.
        self.data_source_label = QtWidgets.QLabel("")
        self.data_source_label.setVisible(False)
        self.data_source_label.setStyleSheet(
            f"background: transparent; color: {Color.STATUS_REJECTED}; "
            f"font-weight: 700; padding: 4px 10px 4px 0;"
        )
        sb.addPermanentWidget(self.data_source_label)

    def _connect_signals(self) -> None:
        """Connect signals across widgets."""
        self.project_nav.shot_selected.connect(self._on_shot_selected)
        self.asset_browser.asset_selected.connect(self._on_asset_selected)
        self.asset_browser.message.connect(self.set_status)

    # ── Data source ──────────────────────────────────────────

    def _announce_data_source(self) -> None:
        """Say out loud when the window is showing mock data.

        The DB probe has to swallow its exception (a broken database must not
        stop the window from opening) — which also made "not connected" look
        exactly like "connected": the user clicked through fake rows and only
        the row count gave it away. The DAL records the reason; show it.
        """
        from asset_manager.ui.mock_data import MockAssetService

        self._mock_reason: str | None = None

        title = f"Asset Manager v{__version__}"
        if self._plugin is not None:
            title += f" — hosted in {self._plugin.name}"

        if isinstance(self._service, MockAssetService):
            from asset_manager.dal.database import LAST_UNAVAILABLE_REASON

            self._mock_reason = LAST_UNAVAILABLE_REASON or "database unreachable"
            title += " — mock data"
            short = self._mock_reason
            if len(short) > 90:
                short = short[:87] + "..."
            self.data_source_label.setText(f"MOCK DATA — {short}")
            self.data_source_label.setToolTip(self._mock_reason)
            self.data_source_label.setVisible(True)

        self.setWindowTitle(title)

    # ── Context auto-detection ───────────────────────────────

    def _apply_context(self) -> None:
        """Auto-select show/seq/shot from VFXContext on startup."""
        ctx = self._context
        if not ctx.is_valid:
            return

        # Select show (triggers sequence population)
        self.project_nav.select_show(ctx.show)

        if ctx.sequence:
            # Select sequence (triggers shot population)
            self.project_nav.select_sequence(ctx.sequence)

            # Select specific shot, or fall back to first
            if ctx.shot:
                self.project_nav.select_shot(ctx.shot)
            else:
                self.project_nav.select_first_shot()

    # ── Slots ─────────────────────────────────────────────────

    def _on_shot_selected(self, show: str, seq: str, shot: str) -> None:
        """Load published assets for the selected shot."""
        publishes = self._service.list_publishes(shot)
        self.asset_browser.set_assets(publishes)
        self.asset_detail.clear()
        # Two numbers, because one row is no longer one asset: re_test_001_fx
        # is one asset and two publishes (script v005, cache v003).
        assets = {row.name for row in publishes}
        self.set_status(
            f"{show} › {seq} › {shot}  "
            f"({len(assets)} assets · {len(publishes)} publishes)"
        )

    def _on_asset_selected(self, asset) -> None:
        """Show detail for the selected asset."""
        self.asset_detail.show_asset(asset)
        self.set_status(f"{asset.name}  {asset.label}")

    # ── Public API ────────────────────────────────────────────

    def reload_data(self) -> None:
        """Re-query the database and repaint whatever the window shows now.

        A window that is merely re-shown is not a window that is up to date.
        The DCC launcher keeps one window per session and only calls
        ``show()`` when the menu item is clicked again, so a publish made in
        between stayed invisible: every row was built at open time. Measured
        in Houdini (2026-11-28): PostgreSQL held ``re_test_001_fx v007`` while
        the reopened window still showed ``v005``.

        Everything the window displays hangs off the shot selection, so
        reloading the navigation widget reloads the window.
        """
        self.project_nav.reload()

    def set_status(self, message: str) -> None:
        """Set the status bar message."""
        self.status_label.setText(message)


# ──────────────────────────────────────────────────────────────
# Standalone Entry Point
# ──────────────────────────────────────────────────────────────


def run_standalone() -> None:
    """Launch the Asset Manager UI as a standalone application.

    Reads VFXContext from environment variables automatically.
    If env vars are set (e.g. SHOW=CyberPunk SEQ=seq001_city),
    the UI will auto-navigate to that context.
    """
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(master_stylesheet())

    ctx = VFXContext.from_env()
    window = MainWindow(context=ctx)
    window.show()

    sys.exit(call_exec(app))
