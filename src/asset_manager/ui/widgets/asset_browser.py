"""Asset Browser — sortable table of published assets with search.

Layout:

    ┌───────────────────────────────────────────────────┐
    │  🔍 [search assets...]                            │
    ├──────┬──────────┬───────┬────────┬────────┬──────┤
    │ Dept │ Name     │ Ver   │ Status │ Date   │ Who  │  ← clickable headers
    ├──────┼──────────┼───────┼────────┼────────┼──────┤
    │ comp │ city_... │ v003  │ Pub    │ 06-20  │ frank│
    │ fx   │ city_... │ v002  │ Pub    │ 06-21  │ chal │
    │ ...                                                    │
    └──────┴──────────┴───────┴────────┴────────┴──────┘
"""

from __future__ import annotations

from asset_manager.ui.qt_compat import QtWidgets, QtCore, Qt, call_exec
from asset_manager.ui.mock_data import (
    MockAssetService,
    AssetSummary,
    STATUS_LABELS,
)
from asset_manager.ui.styles.theme import Color, FontSize, Styles
from asset_manager.ui.widgets.user_info import UserInfoBar


# ──────────────────────────────────────────────────────────────
# Sortable table widget
# ──────────────────────────────────────────────────────────────


class _ClickableHeader(QtWidgets.QWidget):
    """A single clickable column header with sort arrow indicator."""

    clicked = QtCore.Signal(str)  # column key

    HEADER_NAMES = {
        "department": "Dept",
        "publisher": "Who",
        "published_date": "Date",
        "status": "Status",
        "name": "Name",
        "version": "Version",
    }

    def __init__(self, col_key: str, parent=None):
        super().__init__(parent)
        self.col_key = col_key
        self._ascending = True

        self.setFixedHeight(26)
        self._build_ui()

    def _build_ui(self):
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 4, 0)

        # Transparent background to inherit parent's panel color
        self.setStyleSheet(
            f"_ClickableHeader {{ background: transparent; }}"
        )

        label_text = self.HEADER_NAMES.get(self.col_key, self.col_key)
        self.label = QtWidgets.QLabel(label_text)
        self.label.setStyleSheet(Styles.table_header())
        self.arrow = QtWidgets.QLabel("  ▲")
        self.arrow.setStyleSheet(
            f"background: transparent; color: {Color.TEXT_MUTED};"
        )
        self.arrow.setVisible(False)

        layout.addWidget(self.label)
        layout.addStretch()
        layout.addWidget(self.arrow)

    def set_active(self, active: bool, ascending: bool):
        """Show/hide sort arrow and set direction."""
        self.arrow.setVisible(active)
        self.arrow.setText("  ▲" if ascending else "  ▼")
        self._ascending = ascending

    def mousePressEvent(self, event):
        """Toggle sort on click."""
        self._ascending = not self._ascending
        self.clicked.emit(self.col_key)


class AssetBrowserWidget(QtWidgets.QWidget):
    """Left panel top: search + sortable asset table."""

    context_menu_requested = QtCore.Signal(AssetSummary, object)  # asset, global_pos

    asset_selected = QtCore.Signal(AssetSummary)  # emitted when user clicks an asset

    # Status-bar chatter (import done / import refused). The container decides
    # where it lands; the widget does not own the status bar.
    message = QtCore.Signal(str)

    def __init__(self, service: MockAssetService | None = None,
                 user_info_bar: UserInfoBar | None = None, parent=None):
        super().__init__(parent)
        self._service = service or MockAssetService()
        self._user_info_bar = user_info_bar
        self._plugin = None  # host DCC plugin, injected by MainWindow
        self._assets: list[AssetSummary] = []
        self._sort_col: str = "department"
        self._sort_asc: bool = True

        self._build_ui()
        self.context_menu_requested.connect(self._show_context_menu)

    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 4, 8)
        layout.setSpacing(8)

        # ── Search row: user info (left) + spacer + search (right) ──

        search_row = QtWidgets.QHBoxLayout()
        search_row.setContentsMargins(0, 0, 0, 0)
        search_row.setSpacing(8)

        if self._user_info_bar:
            search_row.addWidget(self._user_info_bar)

        search_row.addStretch(3)

        # Default OFF: the artist is usually looking for the newest publish, but
        # "hide everything else" is a decision, not a default.
        self.latest_only = QtWidgets.QCheckBox("Latest only")
        self.latest_only.setChecked(False)
        self.latest_only.setStyleSheet(
            f"QCheckBox {{ color: {Color.TEXT_PRIMARY}; }}"
        )
        self.latest_only.toggled.connect(self._sort_and_refresh)
        search_row.addWidget(self.latest_only)

        self.search_input = QtWidgets.QLineEdit()
        self.search_input.setPlaceholderText("Search assets...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setStyleSheet(Styles.search_field())
        search_row.addWidget(self.search_input, stretch=1)

        layout.addLayout(search_row)

        # ── Table area (dark panel: header + separator + scroll) ──

        table_area = QtWidgets.QWidget()
        table_area.setObjectName("assetTableArea")
        table_area.setStyleSheet(
            f"QWidget#assetTableArea {{ background-color: {Color.PANEL}; }}"
        )
        table_layout = QtWidgets.QVBoxLayout(table_area)
        table_layout.setContentsMargins(0, 0, 0, 0)
        table_layout.setSpacing(0)

        # Table header row
        header_row = QtWidgets.QHBoxLayout()
        header_row.setSpacing(0)
        header_row.setContentsMargins(20, 0, 0, 0)

        self._headers: dict[str, _ClickableHeader] = {}
        col_widths = {
            "department": 81,
            "publisher": 94,
            "published_date": 124,
            "status": 111,
            "name": 166,
            "version": 120,
            "latest": 56,
        }
        for col_key in ["department", "publisher", "published_date",
                         "status", "name", "version", "latest"]:
            h = _ClickableHeader(col_key)
            h.setFixedWidth(col_widths.get(col_key, 80))
            h.clicked.connect(self._on_header_clicked)
            self._headers[col_key] = h
            header_row.addWidget(h)

        # Push headers to the left — absorb extra space
        header_row.addStretch()

        table_layout.addLayout(header_row)

        # Separator
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet(Styles.h_divider())
        table_layout.addWidget(sep)

        # Table body (scrollable asset rows)
        self.scroll = QtWidgets.QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet(
            f"QScrollArea {{ background-color: {Color.PANEL}; border: none; border-radius: 0; }}"
            f"QScrollArea > QWidget {{ background-color: {Color.PANEL}; }}"
            f"QScrollArea > QWidget > QWidget {{ background-color: {Color.PANEL}; }}"
        )

        self.container = QtWidgets.QWidget()
        self.container.setObjectName("assetContainer")
        self.container.setStyleSheet(
            f"QWidget#assetContainer {{ background-color: {Color.PANEL}; }}"
        )
        self.rows_layout = QtWidgets.QVBoxLayout(self.container)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(1)
        self.rows_layout.addStretch()

        self.scroll.setWidget(self.container)
        table_layout.addWidget(self.scroll, stretch=1)

        layout.addWidget(table_area, stretch=1)

        # ── Connect search ───────────────────────────────────

        self.search_input.textChanged.connect(self._on_search)

    # ── Data population ──────────────────────────────────────

    def set_plugin(self, plugin) -> None:
        """Tell the browser which DCC is hosting this window (may be None).

        The widget never imports a DCC itself — it only forwards the plugin to
        ``core.import_dispatch`` when the user asks for an import.
        """
        self._plugin = plugin

    def set_assets(self, assets: list[AssetSummary]):
        """Load and display assets."""
        self._assets = list(assets)
        self._sort_and_refresh()
        # Reset search
        self.search_input.blockSignals(True)
        self.search_input.clear()
        self.search_input.blockSignals(False)

    def _rebuild_rows(self, assets: list[AssetSummary]):
        """Clear and rebuild the asset row list."""
        self._clear_rows()

        self._row_widgets = []
        for index, asset in enumerate(assets):
            # Zebra follows the *visible* order, so it is recomputed here — after
            # sorting and the Latest-only filter — and never on the data model.
            row = _AssetRow(asset, alternate=bool(index % 2))
            row.clicked.connect(self._on_row_clicked)
            self.rows_layout.insertWidget(self.rows_layout.count() - 1, row)
            self._row_widgets.append(row)

    def _clear_rows(self):
        if hasattr(self, "_row_widgets"):
            for w in self._row_widgets:
                self.rows_layout.removeWidget(w)
                w.deleteLater()
        self._row_widgets = []

    # ── Sorting ──────────────────────────────────────────────

    def _on_header_clicked(self, col_key: str):
        """Handle header click — toggle sort."""
        is_same = col_key == self._sort_col
        self._sort_col = col_key
        if is_same:
            self._sort_asc = not self._sort_asc
        else:
            self._sort_asc = True

        self._update_header_indicators()
        self._sort_and_refresh()

    def _update_header_indicators(self):
        for key, h in self._headers.items():
            h.set_active(key == self._sort_col,
                         self._sort_asc if key == self._sort_col else True)

    def _sort_and_refresh(self):
        """Sort current assets and rebuild rows."""
        query = self.search_input.text().strip()
        if query:
            q = query.lower()
            filtered = [a for a in self._assets
                        if q in a.name.lower() or q in a.department.lower()]
        else:
            filtered = list(self._assets)

        if getattr(self, "latest_only", None) is not None and self.latest_only.isChecked():
            filtered = [a for a in filtered if getattr(a, "is_latest", True)]

        sorted_assets = self._service.sort_assets(
            filtered, self._sort_col, reverse=not self._sort_asc
        )
        self._rebuild_rows(sorted_assets)

    # ── Search ───────────────────────────────────────────────

    def _on_search(self, text: str):
        """Filter rows as user types."""
        self._sort_and_refresh()

    # ── Selection ────────────────────────────────────────────

    def _on_row_clicked(self, asset: AssetSummary):
        """Emit selection and update row highlights."""
        for w in getattr(self, "_row_widgets", []):
            w.set_selected(w._asset is asset)
        self.asset_selected.emit(asset)

    # ── Context menu (right-click) ──────────────────────────

    def _show_context_menu(self, asset: AssetSummary, global_pos):
        """Right-click context menu on an asset row."""
        menu = QtWidgets.QMenu(self)

        # Status submenu
        status_menu = menu.addMenu("Change Status")
        for status_key, label in [("approved", "Approve"),
                                   ("pending", "Mark Pending"),
                                   ("deprecated", "Deprecate")]:
            if status_key != asset.status:
                action = status_menu.addAction(label)
                action.setData((asset, status_key))

        menu.addSeparator()

        # Import
        imp_action = menu.addAction(f"Import to Scene…")
        imp_action.setData((asset, "import"))

        # PySide2 has only exec_(); PySide6 only exec(). See qt_compat.
        chosen = call_exec(menu, global_pos)
        if chosen is None:
            return
        data = chosen.data()
        if data is None:
            return

        asset_target, action = data
        if action == "import":
            self._on_import_asset(asset_target)
        else:
            self._on_change_status(asset_target, action)

    def _on_change_status(self, asset: AssetSummary, new_status: str):
        """Change the status of an asset version via the service."""
        try:
            self._service.update_asset_status(
                asset_name=asset.name,
                version=asset.label,
                new_status=new_status,
                publish_type=asset.publish_type,
                stream_version=asset.stream_version,
            )
            # Sync in-memory list so the row refreshes visually. Match on the
            # stream: `v003` alone appears in two rows on a two-stream asset.
            for a in self._assets:
                if (a.name == asset.name
                        and a.publish_type == asset.publish_type
                        and a.stream_version == asset.stream_version):
                    a.status = new_status
                    break
            asset.status = new_status
            self.set_assets(self._assets)
            # Re-select the updated row
            for w in getattr(self, "_row_widgets", []):
                if w._asset is asset:
                    w.set_selected(True)
            self.asset_selected.emit(asset)
        except Exception as e:
            from asset_manager.ui.qt_compat import QtWidgets as QW
            QW.QMessageBox.warning(self, "Status Error", str(e))

    def _on_import_asset(self, asset: AssetSummary):
        """Hand this row's file to the host DCC (dispatch lives in core)."""
        from asset_manager.core.import_dispatch import import_into_host
        from asset_manager.ui.qt_compat import QtWidgets as QW

        outcome = import_into_host(self._plugin, asset.file_path)
        if outcome.ok:
            self.message.emit(outcome.message)
            return

        # Failure is a normal event (file moved, publish root not mounted, no
        # host DCC) — the dialog is the only place the user can learn *why*.
        QW.QMessageBox.warning(self, "Import Asset", outcome.message)


# ──────────────────────────────────────────────────────────────
# Single asset row
# ──────────────────────────────────────────────────────────────


class _AssetRow(QtWidgets.QFrame):
    """A single row in the asset table."""

    clicked = QtCore.Signal(AssetSummary)

    def __init__(self, asset: AssetSummary, alternate: bool = False, parent=None):
        super().__init__(parent)
        self._asset = asset
        self._alternate = alternate
        self._selected = False
        self.setFixedHeight(24)
        self._build_ui(asset)

    def _build_ui(self, asset: AssetSummary):
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(20, 0, 4, 0)
        layout.setSpacing(0)

        # Give the item its own stylesheet to override app-level QWidget bg
        self._apply_style()

        col_widths = {
            "department": 81,
            "publisher": 94,
            "published_date": 124,
            "status": 111,
            "name": 166,
            "version": 120,
            "latest": 56,
        }

        cells = [
            asset.department,
            asset.publisher,
            asset.published_date,
            STATUS_LABELS.get(asset.status, asset.status),
            asset.name,
            asset.label,
            "●" if getattr(asset, "is_latest", True) else "",
        ]
        keys = ["department", "publisher", "published_date",
                "status", "name", "version", "latest"]

        for i, (cell_text, key) in enumerate(zip(cells, keys)):
            label = QtWidgets.QLabel(str(cell_text))
            label.setFixedWidth(col_widths.get(key, 80))
            # Status column gets a coloured label
            if key == "latest":
                label.setStyleSheet(
                    f"background: transparent; "
                    f"color: {Color.status_color('published')};"
                )
            elif key == "status":
                st = asset.status
                colour = Color.status_color(st)
                label.setStyleSheet(
                    f"background: transparent; color: {colour}; "
                    f"font-weight: 600;"
                )
            else:
                label.setStyleSheet(
                    f"background: transparent; color: {Color.TEXT_PRIMARY};"
                )
            layout.addWidget(label)

        # Push row labels to the left — absorb extra space
        layout.addStretch()

    def _apply_style(self) -> None:
        """One place that decides the row's look — selection over stripe."""
        self.setStyleSheet(Styles.table_row(
            selected=self._selected, alternate=self._alternate
        ))

    def set_selected(self, selected: bool):
        """Highlight this row when selected (the stripe comes back on deselect)."""
        self._selected = selected
        self._apply_style()

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        self.clicked.emit(self._asset)

    def contextMenuEvent(self, event):
        """Right-click: emit context_menu_requested for the parent to handle."""
        # Find parent AssetBrowserWidget and emit on its signal
        parent = self.parent()
        while parent is not None:
            if hasattr(parent, 'context_menu_requested'):
                parent.context_menu_requested.emit(self._asset, event.globalPos())
                event.accept()
                return
            parent = parent.parent()
        event.ignore()
