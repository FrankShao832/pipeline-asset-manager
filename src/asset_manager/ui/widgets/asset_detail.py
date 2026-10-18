"""Asset Detail — selected asset information pane.

Layout (bottom of left panel):

    ┌──────────────────────────────────────────┐
    │  Asset Detail                             │
    │  ─────────────────────────────────────    │
    │  Name:     cy_city_0010_comp              │
    │  Dept:     comp                           │
    │  Ver:      v003   Status: Published       │
    │  Path:     /publish/.../v003/...          │
    │  By:       frank  2026-06-20              │
    │  Notes:    Final composite with color...  │
    │                                           │
    │  ── Feedback ──                           │
    │  06-21  Supe:  Approved ✓                 │
    │  06-20  Supe:  Saturation... ✗            │
    │                                           │
    │  ── Versions ──                           │
    │  v003 (current)  Published                │
    │  v002            Approved                 │
    │  v001            Deprecated               │
    └──────────────────────────────────────────┘
"""

from __future__ import annotations

from asset_manager.ui.qt_compat import QtWidgets, Qt
from asset_manager.ui.mock_data import (
    MockAssetService,
    AssetSummary,
    AssetDetail,
    STATUS_LABELS,
)
from asset_manager.ui.styles.theme import Color, FontSize, Styles


class AssetDetailWidget(QtWidgets.QWidget):
    """Bottom of left panel: shows details of selected asset."""

    def __init__(self, service: MockAssetService | None = None, parent=None):
        super().__init__(parent)
        self._service = service or MockAssetService()
        self._detail: AssetDetail | None = None

        self._build_ui()

    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 4, 8)
        layout.setSpacing(8)

        # Dark panel container — matches asset list's table_area approach
        panel = QtWidgets.QWidget()
        panel.setObjectName("detailPanel")
        panel.setStyleSheet(
            f"QWidget#detailPanel {{ background-color: {Color.PANEL}; }}"
        )
        panel_layout = QtWidgets.QVBoxLayout(panel)
        panel_layout.setContentsMargins(8, 4, 8, 4)
        panel_layout.setSpacing(2)

        # Title (same style as "Feedback" / "Versions")
        title = QtWidgets.QLabel("Asset Detail")
        title.setStyleSheet(Styles.label_subsection())
        panel_layout.addWidget(title)

        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet(Styles.h_divider())
        panel_layout.addWidget(sep)

        # Info fields
        self._fields: dict[str, QtWidgets.QLabel] = {}
        for label_text in ("Name", "Dept", "Version", "Status",
                           "Path", "Publisher", "Date", "Notes"):
            row = QtWidgets.QHBoxLayout()
            lbl = QtWidgets.QLabel(f"{label_text}:")
            lbl.setFixedWidth(60)
            lbl.setStyleSheet(Styles.label_field_name())
            val = QtWidgets.QLabel("")
            val.setWordWrap(True)
            val.setStyleSheet(Styles.label_field_value())
            self._fields[label_text.lower()] = val
            row.addWidget(lbl)
            row.addWidget(val, stretch=1)
            panel_layout.addLayout(row)

        # ── Feedback section ─────────────────────────────────
        panel_layout.addSpacing(6)
        fb_title = QtWidgets.QLabel("Feedback")
        fb_title.setStyleSheet(Styles.label_subsection())
        panel_layout.addWidget(fb_title)
        fb_sep = QtWidgets.QFrame()
        fb_sep.setFrameShape(QtWidgets.QFrame.HLine)
        fb_sep.setStyleSheet(Styles.h_divider())
        panel_layout.addWidget(fb_sep)

        self.feedback_scroll = QtWidgets.QScrollArea()
        self.feedback_scroll.setWidgetResizable(True)
        self.feedback_scroll.setFixedHeight(80)
        self.feedback_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.feedback_scroll.setStyleSheet(
            f"QScrollArea {{ background-color: {Color.PANEL}; border: none; }}"
            f"QScrollArea > QWidget {{ background-color: {Color.PANEL}; }}"
            f"QScrollArea > QWidget > QWidget {{ background-color: {Color.PANEL}; }}"
        )
        self.feedback_container = QtWidgets.QWidget()
        self.feedback_container.setStyleSheet(
            f"background-color: {Color.PANEL};"
        )
        self.feedback_layout = QtWidgets.QVBoxLayout(self.feedback_container)
        self.feedback_layout.setContentsMargins(0, 0, 0, 0)
        self.feedback_layout.setSpacing(1)
        self.feedback_layout.addStretch()
        self.feedback_scroll.setWidget(self.feedback_container)
        panel_layout.addWidget(self.feedback_scroll)

        # ── Feedback input ──────────────────────────────────
        fb_input_row = QtWidgets.QHBoxLayout()
        fb_input_row.setSpacing(4)

        self.feedback_input = QtWidgets.QLineEdit()
        self.feedback_input.setPlaceholderText("Add feedback…")
        self.feedback_input.setStyleSheet(Styles.search_field())
        fb_input_row.addWidget(self.feedback_input, stretch=1)

        self.fb_submit_btn = QtWidgets.QPushButton("Submit")
        self.fb_submit_btn.setFixedWidth(80)
        self.fb_submit_btn.setStyleSheet(Styles.primary_button())
        self.fb_submit_btn.clicked.connect(self._on_submit_feedback)
        fb_input_row.addWidget(self.fb_submit_btn)

        panel_layout.addLayout(fb_input_row)

        # ── Versions section ─────────────────────────────────
        panel_layout.addSpacing(6)
        ver_title = QtWidgets.QLabel("Versions")
        ver_title.setStyleSheet(Styles.label_subsection())
        panel_layout.addWidget(ver_title)
        ver_sep = QtWidgets.QFrame()
        ver_sep.setFrameShape(QtWidgets.QFrame.HLine)
        ver_sep.setStyleSheet(Styles.h_divider())
        panel_layout.addWidget(ver_sep)

        self.version_scroll = QtWidgets.QScrollArea()
        self.version_scroll.setWidgetResizable(True)
        self.version_scroll.setFixedHeight(60)
        self.version_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.version_scroll.setStyleSheet(
            f"QScrollArea {{ background-color: {Color.PANEL}; border: none; }}"
            f"QScrollArea > QWidget {{ background-color: {Color.PANEL}; }}"
            f"QScrollArea > QWidget > QWidget {{ background-color: {Color.PANEL}; }}"
        )
        self.version_container = QtWidgets.QWidget()
        self.version_container.setStyleSheet(
            f"background-color: {Color.PANEL};"
        )
        self.version_layout = QtWidgets.QVBoxLayout(self.version_container)
        self.version_layout.setContentsMargins(0, 0, 0, 0)
        self.version_layout.setSpacing(1)
        self.version_layout.addStretch()
        self.version_scroll.setWidget(self.version_container)
        panel_layout.addWidget(self.version_scroll)

        panel_layout.addStretch()

        layout.addWidget(panel, stretch=1)

        # Start empty
        self.clear()

    def clear(self):
        """Reset to empty state."""
        self._detail = None
        for val in self._fields.values():
            val.setText("")
        self._clear_feedback()
        self._clear_versions()
        self.feedback_input.clear()

    def show_asset(self, asset: AssetSummary):
        """Load and display full detail for an asset."""
        detail = self._service.get_asset_detail(asset)
        self._detail = detail

        self._fields["name"].setText(detail.name)
        self._fields["dept"].setText(detail.department)
        self._fields["version"].setText(detail.current_version)
        self._fields["status"].setText(STATUS_LABELS.get(detail.status, detail.status))
        self._fields["status"].setStyleSheet(
            f"background: transparent; color: {Color.status_color(detail.status)}; "
            f"font-weight: 700;"
        )
        self._fields["path"].setText(detail.file_path)
        self._fields["publisher"].setText(detail.publisher)
        self._fields["date"].setText(detail.published_date)
        self._fields["notes"].setText(detail.notes)

        self._populate_feedback(detail.feedback)
        self._populate_versions(detail.versions)
        self.feedback_input.clear()

    # ── Feedback submission ─────────────────────────────────

    def _on_submit_feedback(self):
        """Submit feedback for the current asset."""
        if not self._detail:
            return
        message = self.feedback_input.text().strip()
        if not message:
            return

        # Get author from UserInfoBar if available, else system user
        author = self._detect_author()

        try:
            self._service.add_feedback(
                asset_name=self._detail.name,
                author=author,
                message=message,
                resolution="pending",
            )
            # Refresh the detail view
            from asset_manager.ui.mock_data import AssetSummary
            self.show_asset(AssetSummary(
                name=self._detail.name,
                department=self._detail.department,
                version=self._detail.current_version,
                status=self._detail.status,
                file_path=self._detail.file_path,
                published_date=self._detail.published_date,
                publisher=self._detail.publisher,
                notes=self._detail.notes,
            ))
        except Exception as e:
            from asset_manager.ui.qt_compat import QtWidgets as QW
            QW.QMessageBox.warning(self, "Feedback Error", str(e))

    @staticmethod
    def _detect_author() -> str:
        """Get the current username for feedback authorship."""
        import getpass, os
        return (os.getenv("AM_USER_NAME") or "").strip() or getpass.getuser()

    def _populate_feedback(self, feedback):
        self._clear_feedback()
        for fb in feedback:
            icon = "✓" if fb.resolution == "approved" else "✗" if fb.resolution == "rejected" else "…"
            text = f"{fb.date}  {fb.author}:  {fb.message}  ({icon})"
            line = QtWidgets.QLabel(text)
            line.setWordWrap(True)
            # Colour based on resolution
            if fb.resolution == "approved":
                line.setStyleSheet(
                    f"background: transparent; color: {Color.STATUS_PUBLISHED};"
                )
            elif fb.resolution == "rejected":
                line.setStyleSheet(
                    f"background: transparent; color: {Color.STATUS_REJECTED};"
                )
            else:
                line.setStyleSheet(
                    f"background: transparent; color: {Color.TEXT_MUTED};"
                )
            self.feedback_layout.insertWidget(self.feedback_layout.count() - 1, line)

    def _clear_feedback(self):
        while self.feedback_layout.count() > 1:
            item = self.feedback_layout.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()

    def _populate_versions(self, versions):
        self._clear_versions()
        for v in versions:
            current = " (current)" if v.version == (self._detail.current_version if self._detail else "") else ""
            text = f"{v.version}{current}  {STATUS_LABELS.get(v.status, v.status)}  {v.published_date}"
            line = QtWidgets.QLabel(text)
            colour = Color.status_color(v.status)
            line.setStyleSheet(
                f"background: transparent; color: {colour};"
            )
            self.version_layout.insertWidget(self.version_layout.count() - 1, line)

    def _clear_versions(self):
        while self.version_layout.count() > 1:
            item = self.version_layout.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
