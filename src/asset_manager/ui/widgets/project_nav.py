"""Project navigation widget — breadcrumb + searchable shot list.

Layout:

    ┌──────────────────────────────────────────┐
    │  [Show ▼]  ›  [Seq ▼]                   │
    ├──────────────────────────────────────────┤
    │  🔍 [search shots...]                    │
    ├──────────────────────────────────────────┤
    │  shot_0010                               │
    │  shot_0020                               │
    │  shot_0030                               │
    │  ...                                     │
    ├──────────────────────────────────────────┤
    │  24 shots                                │
    └──────────────────────────────────────────┘
"""

from __future__ import annotations

from asset_manager.ui.qt_compat import QtWidgets, QtCore, Qt, Signal
from asset_manager.ui.mock_data import MockAssetService
from asset_manager.ui.styles.theme import Color, FontSize, Styles


# ──────────────────────────────────────────────────────────────
# Shot list item (single row)
# ──────────────────────────────────────────────────────────────


class _ShotItem(QtWidgets.QFrame):
    """A single shot row in the shot list."""

    clicked = Signal(str)  # shot name

    def __init__(self, name: str, parent=None):
        super().__init__(parent)
        self.shot_name = name
        self.setFixedHeight(26)
        self._build_ui(name)

    def _build_ui(self, name: str):
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(8, 0, 8, 0)
        layout.setSpacing(6)

        self.name_label = QtWidgets.QLabel(name)
        self.name_label.setStyleSheet(
            f"background: transparent; color: {Color.TEXT_PRIMARY};"
        )
        layout.addWidget(self.name_label, stretch=1)

        # Give the item its own stylesheet to override app-level QWidget bg
        self.setStyleSheet(Styles.shot_item())

    def set_selected(self, selected: bool):
        self.setStyleSheet(Styles.shot_item(selected=selected))
        fg = Color.TEXT_SELECTED if selected else Color.TEXT_PRIMARY
        self.name_label.setStyleSheet(
            f"background: transparent; color: {fg}; font-weight: {'700' if selected else 'normal'};"
        )

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        self.clicked.emit(self.shot_name)


# ──────────────────────────────────────────────────────────────
# Project Navigation Widget
# ──────────────────────────────────────────────────────────────


class ProjectNavWidget(QtWidgets.QWidget):
    """Right panel: breadcrumb navigation + searchable shot list."""

    shot_selected = Signal(str, str, str)  # show, sequence, shot

    def __init__(self, service: MockAssetService | None = None, parent=None):
        super().__init__(parent)
        self.setFixedWidth(286)

        self._service = service or MockAssetService()
        self._current_show: str | None = None
        self._current_seq: str | None = None
        self._current_shot: str | None = None

        self._build_ui()
        self._populate_shows()

    # ── UI Construction ───────────────────────────────────────

    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # ── Breadcrumb row ────────────────────────────────────

        breadcrumb = QtWidgets.QHBoxLayout()
        breadcrumb.setSpacing(4)

        self.show_combo = QtWidgets.QComboBox()
        self.show_combo.setMinimumWidth(90)
        self.show_combo.setPlaceholderText("Show...")
        self.show_combo.setStyleSheet(Styles.combo_box())

        sep_label = QtWidgets.QLabel("›")
        sep_label.setStyleSheet(Styles.label_breadcrumb_sep())

        self.seq_combo = QtWidgets.QComboBox()
        self.seq_combo.setMinimumWidth(80)
        self.seq_combo.setPlaceholderText("Seq...")
        self.seq_combo.setStyleSheet(Styles.combo_box())

        breadcrumb.addWidget(self.show_combo)
        breadcrumb.addWidget(sep_label)
        breadcrumb.addWidget(self.seq_combo, stretch=1)

        # Refresh — re-query shows / sequences / shots and re-load the assets
        # of the shot that is currently selected.
        self.refresh_btn = QtWidgets.QPushButton("\u27f3")
        self.refresh_btn.setFixedSize(26, 26)
        self.refresh_btn.setToolTip("Refresh shows / sequences / shots and assets")
        self.refresh_btn.setStyleSheet(Styles.combo_box())
        breadcrumb.addWidget(self.refresh_btn)

        layout.addLayout(breadcrumb)

        # ── Search bar ────────────────────────────────────────

        self.search_input = QtWidgets.QLineEdit()
        self.search_input.setPlaceholderText("Search shots...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setStyleSheet(Styles.search_field())
        layout.addWidget(self.search_input)

        # ── Separator ─────────────────────────────────────────

        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet(Styles.h_divider())
        layout.addWidget(sep)

        # ── Shot panel (header + list, unified dark bg) ──────

        shot_panel = QtWidgets.QWidget()
        shot_panel.setObjectName("shotPanel")
        shot_panel.setStyleSheet(
            f"QWidget#shotPanel {{ background-color: {Color.PANEL}; }}"
        )
        shot_panel_layout = QtWidgets.QVBoxLayout(shot_panel)
        shot_panel_layout.setContentsMargins(0, 0, 0, 0)
        shot_panel_layout.setSpacing(0)

        # Header row inside dark panel
        header = QtWidgets.QWidget()
        header.setStyleSheet("background: transparent;")
        header_layout = QtWidgets.QHBoxLayout(header)
        header_layout.setContentsMargins(8, 2, 8, 2)
        header_label = QtWidgets.QLabel("Shots")
        header_label.setStyleSheet(Styles.table_header())
        header_layout.addWidget(header_label)
        header_layout.addStretch()
        self.count_label = QtWidgets.QLabel("0")
        self.count_label.setStyleSheet(Styles.label_count())
        header_layout.addWidget(self.count_label)
        shot_panel_layout.addWidget(header)

        # Separator
        sep2 = QtWidgets.QFrame()
        sep2.setFrameShape(QtWidgets.QFrame.HLine)
        sep2.setStyleSheet(Styles.h_divider())
        shot_panel_layout.addWidget(sep2)

        # Scroll area (inherits dark bg from shot_panel)
        self.shot_scroll = QtWidgets.QScrollArea()
        self.shot_scroll.setWidgetResizable(True)
        self.shot_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.shot_scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget { background: transparent; }"
        )

        self.shot_container = QtWidgets.QWidget()
        self.shot_container.setObjectName("shotContainer")
        self.shot_container.setStyleSheet(
            "QWidget#shotContainer { background: transparent; }"
        )
        self.shot_list_layout = QtWidgets.QVBoxLayout(self.shot_container)
        self.shot_list_layout.setContentsMargins(0, 0, 0, 0)
        self.shot_list_layout.setSpacing(1)
        self.shot_list_layout.addStretch()

        self.shot_scroll.setWidget(self.shot_container)
        shot_panel_layout.addWidget(self.shot_scroll, stretch=1)

        # Add shot panel to main layout
        layout.addWidget(shot_panel, stretch=1)

        # ── Connect signals ───────────────────────────────────

        self.show_combo.currentIndexChanged.connect(self._on_show_changed)
        self.seq_combo.currentIndexChanged.connect(self._on_seq_changed)
        self.search_input.textChanged.connect(self._on_search)
        self.refresh_btn.clicked.connect(self.reload)

    # ── Data Population ───────────────────────────────────────

    def _populate_shows(self):
        self.show_combo.blockSignals(True)
        self.show_combo.clear()
        self.show_combo.addItems(self._service.get_show_names())
        self.show_combo.blockSignals(False)

        if self.show_combo.count() > 0:
            self.show_combo.setCurrentIndex(0)

    def _populate_sequences(self, show: str):
        self.seq_combo.blockSignals(True)
        self.seq_combo.clear()
        seqs = self._service.get_sequence_names(show)
        if seqs:
            self.seq_combo.addItems(seqs)
        self.seq_combo.blockSignals(False)

        if self.seq_combo.count() > 0:
            self.seq_combo.setCurrentIndex(0)

    def _populate_shots(self, show: str, seq: str):
        self._clear_shot_list()

        shots = self._service.get_shots(show, seq)

        self._shot_items = []
        for shot in shots:
            item = _ShotItem(shot.name)
            item.clicked.connect(self._on_shot_clicked)
            self.shot_list_layout.insertWidget(
                self.shot_list_layout.count() - 1, item
            )
            self._shot_items.append(item)

        self.count_label.setText(str(len(shots)))

    def _clear_shot_list(self):
        if hasattr(self, "_shot_items"):
            for item in self._shot_items:
                self.shot_list_layout.removeWidget(item)
                item.deleteLater()
        self._shot_items = []

    # ── Search ────────────────────────────────────────────────

    def _on_search(self, text: str):
        """Filter shot list as user types."""
        if not self._current_show or not self._current_seq:
            return
        filtered = self._service.search_shots(self._current_show, self._current_seq, text)
        self._rebuild_shot_list(filtered)

    def _rebuild_shot_list(self, shots):
        """Replace shot rows without changing selection state."""
        # Save currently selected shot name
        current_sel = self._current_shot

        self._clear_shot_list()
        self._shot_items = []
        for shot in shots:
            item = _ShotItem(shot.name)
            item.clicked.connect(self._on_shot_clicked)
            if shot.name == current_sel:
                item.set_selected(True)
            self.shot_list_layout.insertWidget(
                self.shot_list_layout.count() - 1, item
            )
            self._shot_items.append(item)

        self.count_label.setText(str(len(shots)))

    # ── Slots ─────────────────────────────────────────────────

    def _on_show_changed(self, index: int):
        show = self.show_combo.currentText()
        if not show:
            return

        self._current_show = show
        self._current_seq = None
        self._current_shot = None

        self.search_input.clear()
        self._populate_sequences(show)

    def _on_seq_changed(self, index: int):
        show = self.show_combo.currentText()
        seq = self.seq_combo.currentText()
        if not show or not seq:
            return

        self._current_seq = seq
        self._current_shot = None

        self.search_input.clear()
        self._populate_shots(show, seq)

    def _on_shot_clicked(self, shot_name: str):
        """Handle shot selection — update highlight."""
        self._current_shot = shot_name
        for item in getattr(self, "_shot_items", []):
            item.set_selected(item.shot_name == shot_name)
        self.shot_selected.emit(
            self._current_show or "",
            self._current_seq or "",
            shot_name,
        )

    # ── Public API ────────────────────────────────────────────

    def reload(self) -> None:
        """Re-query shows / sequences / shots, keeping the current context.

        Refreshing used to repopulate only the show combo. A publish that added
        an asset to the *current* shot therefore left the browser showing stale
        rows — measured: the ⟳ button produced zero ``get_assets`` calls and
        also cleared the shot selection. The missing piece is re-emitting
        ``shot_selected`` for the same shot, which is what makes the asset
        table re-query itself.

        If the shot disappeared from the database, fall back to the first shot
        instead of leaving rows that point at a shot nobody can see.
        """
        prev_show, prev_seq, prev_shot = self.current_context()
        prev_search = self.search_input.text()

        self._populate_shows()  # repopulates and auto-selects the first show

        if prev_show:
            idx = self.show_combo.findText(prev_show)
            if idx >= 0:
                self.show_combo.setCurrentIndex(idx)
        if prev_seq:
            idx = self.seq_combo.findText(prev_seq)
            if idx >= 0:
                self.seq_combo.setCurrentIndex(idx)

        # Restore the filter before re-selecting: the shot may only be visible
        # under the same search text the user left in place.
        if prev_search:
            self.search_input.setText(prev_search)

        if prev_shot and not self.select_shot(prev_shot):
            self.select_first_shot()

    def select_show(self, show: str) -> bool:
        idx = self.show_combo.findText(show)
        if idx >= 0:
            self.show_combo.setCurrentIndex(idx)
            return True
        return False

    def select_sequence(self, seq: str) -> bool:
        idx = self.seq_combo.findText(seq)
        if idx >= 0:
            self.seq_combo.setCurrentIndex(idx)
            return True
        return False

    def select_shot(self, shot: str) -> bool:
        """Select a specific shot by name (if visible in the list)."""
        if not hasattr(self, "_shot_items"):
            return False
        for item in self._shot_items:
            if item.shot_name == shot:
                item.clicked.emit(shot)
                return True
        return False

    def select_first_shot(self) -> bool:
        """Select the first shot in the current list (if any)."""
        if not hasattr(self, "_shot_items") or not self._shot_items:
            return False
        first = self._shot_items[0]
        first.clicked.emit(first.shot_name)
        return True

    def current_context(self) -> tuple[str, str, str | None]:
        return (
            self.show_combo.currentText(),
            self.seq_combo.currentText(),
            self._current_shot,
        )
