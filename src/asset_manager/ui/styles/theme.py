"""Theme constants and QSS builders for Asset Manager.

Architecture (matches the Nuke Asset Browser reference):

    Color       — Central colour palette (single source of truth)
    FontSize    — Typography constants
    Styles      — Factory methods returning QSS strings for each widget type
    master_stylesheet() — Global QSS applied to QApplication

Usage:
    from asset_manager.ui.styles.theme import Color, FontSize, Styles

    label.setStyleSheet(f"color: {Color.TEXT_TITLE}; font-size: {FontSize.TITLE};")
    widget.setStyleSheet(Styles.card())

    # Apply once at app level:
    app.setStyleSheet(master_stylesheet())
"""

from __future__ import annotations


# ──────────────────────────────────────────────────────────────
# Color Palette
# ──────────────────────────────────────────────────────────────
#
# Background hierarchy (lightest → darkest):
#   WINDOW > SURFACE > PANEL
#
# All values derived from the Nuke Asset Browser reference project
# (/Volumes/Dev/dev_nuke/python/asset_browser/ui/theme.py)


class Color:
    """Centralised colour palette — single source of truth for all UI colours."""

    # ── Background ──
    WINDOW = "#2b2b2b"          # Main window, dialog base, card normal
    SURFACE = "#242424"         # Dialog body (slightly darker than window)
    PANEL = "#1e1e1e"           # Sidebar, scroll area, input fields
    CARD_HOVER = "#2d2d2d"      # Hover state for cards / rows
    # Zebra stripe. Tuned twice: #232323 read as "is that a stripe or my
    # eyes"; #262626 is one step stronger and still well under CARD_HOVER,
    # so a striped row never competes with the row under the cursor.
    ROW_STRIPE = "#262626"      # Every other table row (just off PANEL)
    SELECTED = "#2a3d6b"        # Selected / highlighted row (subtle blue)
    SELECTED_HOVER = "#324d7d"  # Hover on selected row

    # ── Button ──
    BTN_NORMAL = "#333"
    BTN_HOVER = "#3a3a3a"
    BTN_PRESSED = "#444"
    BTN_DISABLED = "#888"

    # ── Accent (Blue) ──
    ACCENT = "#3a7bd5"          # Primary action, active state, selection
    ACCENT_HOVER = "#4a8be5"
    ACCENT_PRESSED = "#2a6bc5"
    ACCENT_DISABLED = "#555"

    # ── Border ──
    BORDER = "#3a3a3a"
    BORDER_HOVER = "#444"
    BORDER_ACCENT = "#3a7bd5"
    BORDER_LIGHT = "#333"

    # ── Text ──
    TEXT_PRIMARY = "#d4d4d4"
    TEXT_TITLE = "#ffffff"
    TEXT_SECONDARY = "#bcbcbc"
    TEXT_MUTED = "#999999"
    TEXT_SMALL = "#666666"
    TEXT_PLACEHOLDER = "#666666"
    TEXT_SELECTED = "#ffffff"

    # ── Status colours ──
    STATUS_PUBLISHED = "#64b5f6"     # Blue
    STATUS_APPROVED = "#4caf50"      # Green
    STATUS_PENDING = "#ffb74d"       # Orange
    STATUS_REJECTED = "#ef5350"      # Red
    STATUS_DEPRECATED = "#888"       # Grey
    STATUS_DRAFT = "#ce93d8"         # Purple

    # ── Special ──
    TRANSPARENT = "transparent"
    SUCCESS_BG = "#1a3a1a"
    SUCCESS_BG_HOVER = "#2a5a2a"
    ERROR_BG = "#3a1a1a"
    INFO_BG = "#1a2a3a"
    DIVIDER = "#333333"

    # ── Dark theme (alias for convenience) ──
    DARK = "#1e1e1e"

    @classmethod
    def status_color(cls, status: str) -> str:
        """Return the colour for a given status key."""
        palette = {
            "published": cls.STATUS_PUBLISHED,
            "approved": cls.STATUS_APPROVED,
            "pending": cls.STATUS_PENDING,
            "rejected": cls.STATUS_REJECTED,
            "deprecated": cls.STATUS_DEPRECATED,
            "draft": cls.STATUS_DRAFT,
        }
        return palette.get(status.lower(), cls.TEXT_MUTED)


# ──────────────────────────────────────────────────────────────
# Typography
# ──────────────────────────────────────────────────────────────


class FontSize:
    """Centralised font-size constants."""

    TITLE = "16px"
    HEADER = "15px"
    TAB = "14px"
    BODY = "13px"
    SMALL = "11px"
    TINY = "9px"
    BUTTON = "12px"


# ──────────────────────────────────────────────────────────────
# QSS Builders
# ──────────────────────────────────────────────────────────────


class Styles:
    """Factory for reusable QSS snippet strings.

    Each classmethod returns a complete QSS block ready for ``setStyleSheet()``
    on a specific widget or widget class.
    """

    # ── Labels ────────────────────────────────────────────────

    @classmethod
    def label_section(cls) -> str:
        """Section header label (e.g. "Asset Detail", "Feedback")."""
        return f"""
            QLabel {{
                color: {Color.TEXT_TITLE};
                font-size: {FontSize.TAB};
                font-weight: 700;
                padding: 4px 0;
                background: transparent;
            }}
        """

    @classmethod
    def label_subsection(cls) -> str:
        """Sub-section label (e.g. "Versions", "Feedback" in detail pane)."""
        return f"""
            QLabel {{
                color: {Color.TEXT_SECONDARY};
                font-size: {FontSize.SMALL};
                font-weight: 700;
                text-transform: uppercase;
                padding: 6px 0 2px;
                background: transparent;
            }}
        """

    @classmethod
    def label_field_name(cls) -> str:
        """Field name in a detail view (e.g. "Name:", "Dept:")."""
        return f"""
            QLabel {{
                color: {Color.TEXT_MUTED};
                font-size: {FontSize.BODY};
                background: transparent;
            }}
        """

    @classmethod
    def label_field_value(cls) -> str:
        """Field value in a detail view."""
        return f"""
            QLabel {{
                color: {Color.TEXT_PRIMARY};
                font-size: {FontSize.BODY};
                background: transparent;
            }}
        """

    @classmethod
    def label_count(cls) -> str:
        """Shot count badge (e.g. "24")."""
        return f"""
            QLabel {{
                color: {Color.TEXT_MUTED};
                font-size: {FontSize.SMALL};
                background: transparent;
            }}
        """

    @classmethod
    def label_breadcrumb_sep(cls) -> str:
        """Breadcrumb separator label (e.g. "›")."""
        return f"""
            QLabel {{
                color: {Color.TEXT_MUTED};
                font-size: {FontSize.HEADER};
                background: transparent;
            }}
        """

    # ── Buttons ───────────────────────────────────────────────

    @classmethod
    def primary_button(cls, *, bg: str = "", hover: str = "",
                       pressed: str = "") -> str:
        """Blue accent button (apply, save, confirm)."""
        bg = bg or Color.ACCENT
        hover = hover or Color.ACCENT_HOVER
        pressed = pressed or Color.ACCENT_PRESSED
        return f"""
            QPushButton {{
                background-color: {bg};
                color: {Color.TEXT_TITLE};
                border: none;
                border-radius: 4px;
                padding: 5px 18px;
                font-size: {FontSize.BUTTON};
                font-weight: 700;
            }}
            QPushButton:hover {{
                background-color: {hover};
            }}
            QPushButton:pressed {{
                background-color: {pressed};
            }}
            QPushButton:disabled {{
                background-color: {Color.BTN_DISABLED};
                color: {Color.TEXT_MUTED};
            }}
        """

    @classmethod
    def secondary_button(cls) -> str:
        """Grey button (cancel, close)."""
        return f"""
            QPushButton {{
                background-color: {Color.BTN_NORMAL};
                color: {Color.TEXT_PRIMARY};
                border: 1px solid {Color.BORDER};
                border-radius: 4px;
                padding: 5px 18px;
                font-size: {FontSize.BUTTON};
            }}
            QPushButton:hover {{
                background-color: {Color.BTN_HOVER};
                border: 1px solid {Color.BORDER_HOVER};
            }}
            QPushButton:pressed {{
                background-color: {Color.BTN_PRESSED};
            }}
            QPushButton:disabled {{
                background-color: {Color.SURFACE};
                color: {Color.TEXT_MUTED};
            }}
        """

    @classmethod
    def icon_button(cls) -> str:
        """Flat icon tool button (e.g. settings ⚙️, refresh)."""
        return f"""
            QPushButton {{
                border: none;
                font-size: {FontSize.HEADER};
                background: transparent;
                color: {Color.TEXT_MUTED};
            }}
            QPushButton:hover {{
                background: {Color.BTN_NORMAL};
                border-radius: 4px;
                color: {Color.TEXT_TITLE};
            }}
        """

    @classmethod
    def flat_button(cls) -> str:
        """Flat text button (link-like)."""
        return f"""
            QPushButton {{
                background: transparent;
                border: none;
                color: {Color.ACCENT};
                font-size: {FontSize.BODY};
                text-align: left;
                padding: 2px 4px;
            }}
            QPushButton:hover {{
                color: {Color.ACCENT_HOVER};
            }}
        """

    # ── Input fields ──────────────────────────────────────────

    @classmethod
    def input_field(cls, *, error: bool = False) -> str:
        """QLineEdit text input."""
        border_color = "#e04e4e" if error else Color.BORDER
        return f"""
            QLineEdit {{
                background-color: {Color.PANEL};
                color: {Color.TEXT_PRIMARY};
                border: 1px solid {border_color};
                border-radius: 4px;
                padding: 4px 8px;
                font-size: {FontSize.BODY};
                selection-background-color: {Color.ACCENT};
            }}
            QLineEdit:focus {{
                border: 1px solid {Color.BORDER_ACCENT};
            }}
            QLineEdit::placeholder {{
                color: {Color.TEXT_PLACEHOLDER};
            }}
            QLineEdit:disabled {{
                background-color: {Color.SURFACE};
                color: {Color.TEXT_MUTED};
            }}
        """

    @classmethod
    def search_field(cls) -> str:
        """Search input (with rounded corners, transparent bg variant)."""
        return f"""
            QLineEdit {{
                background-color: {Color.PANEL};
                color: {Color.TEXT_PRIMARY};
                border: 1px solid {Color.BORDER};
                border-radius: 6px;
                padding: 4px 10px;
                font-size: {FontSize.BODY};
                selection-background-color: {Color.ACCENT};
            }}
            QLineEdit:focus {{
                border: 1px solid {Color.BORDER_ACCENT};
            }}
            QLineEdit::placeholder {{
                color: {Color.TEXT_PLACEHOLDER};
            }}
        """

    # ── ComboBox ──────────────────────────────────────────────

    @classmethod
    def combo_box(cls) -> str:
        """Dropdown combo box (Show / Seq selectors)."""
        return f"""
            QComboBox {{
                background-color: {Color.PANEL};
                color: {Color.TEXT_PRIMARY};
                border: 1px solid {Color.BORDER};
                border-radius: 4px;
                padding: 3px 6px;
                font-size: {FontSize.BODY};
            }}
            QComboBox:focus {{
                border: 1px solid {Color.BORDER_ACCENT};
            }}
            QComboBox::drop-down {{
                border: none;
                width: 20px;
            }}
            QComboBox::down-arrow {{
                image: none;
                width: 0;
            }}
            QComboBox QAbstractItemView {{
                background-color: {Color.WINDOW};
                border: 1px solid {Color.BORDER};
                selection-background-color: {Color.ACCENT};
                selection-color: {Color.TEXT_SELECTED};
                color: {Color.TEXT_PRIMARY};
                outline: none;
            }}
            QComboBox QAbstractItemView::item {{
                padding: 4px 8px;
                min-height: 22px;
            }}
            QComboBox QAbstractItemView::item:hover {{
                background-color: {Color.BTN_HOVER};
            }}
        """

    # ── Scroll Areas ──────────────────────────────────────────

    @classmethod
    def scroll_area(cls) -> str:
        """Scroll area with transparent viewport."""
        return f"""
            QScrollArea {{
                border: none;
                background: transparent;
                border-radius: 0;
            }}
            QScrollArea > QWidget > QWidget {{
                background: transparent;
            }}
        """

    @classmethod
    def scroll_bar(cls) -> str:
        """Custom dark scrollbar — vertical + horizontal."""
        return f"""
            QScrollBar:vertical {{
                background: {Color.PANEL};
                width: 8px;
                margin: 0;
            }}
            QScrollBar::handle:vertical {{
                background: {Color.BORDER};
                min-height: 30px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {Color.BORDER_HOVER};
            }}
            QScrollBar::handle:vertical:pressed {{
                background: {Color.BTN_PRESSED};
            }}
            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {{
                height: 0;
            }}
            QScrollBar::add-page:vertical,
            QScrollBar::sub-page:vertical {{
                background: none;
            }}

            QScrollBar:horizontal {{
                background: {Color.PANEL};
                height: 8px;
                margin: 0;
            }}
            QScrollBar::handle:horizontal {{
                background: {Color.BORDER};
                min-width: 30px;
                border-radius: 4px;
            }}
            QScrollBar::handle:horizontal:hover {{
                background: {Color.BORDER_HOVER};
            }}
            QScrollBar::handle:horizontal:pressed {{
                background: {Color.BTN_PRESSED};
            }}
            QScrollBar::add-line:horizontal,
            QScrollBar::sub-line:horizontal {{
                width: 0;
            }}
            QScrollBar::add-page:horizontal,
            QScrollBar::sub-page:horizontal {{
                background: none;
            }}
        """

    # ── Tables / Rows ─────────────────────────────────────────

    @classmethod
    def table_header(cls) -> str:
        """Clickable column header label."""
        return f"""
            QLabel {{
                color: {Color.TEXT_SECONDARY};
                font-size: {FontSize.HEADER};
                font-weight: 700;
                background: transparent;
            }}
        """

    @classmethod
    def table_row(cls, *, selected: bool = False,
                  alternate: bool = False) -> str:
        """Asset table data row.

        ``alternate`` paints the zebra stripe. It is a *background* rather than a
        border or a 1px separator because rows sit 1px apart already: a border
        would read as a line, a fill reads as a band, and the eye can follow a
        band back to the first column at 178px-wide Name cells.
        """
        if selected:
            return f"""
                _AssetRow {{
                    background-color: {Color.SELECTED};
                    border: none;
                    border-radius: 2px;
                }}
            """
        if alternate:
            return f"""
                _AssetRow {{
                    background-color: {Color.ROW_STRIPE};
                    border: none;
                    border-radius: 2px;
                }}
                _AssetRow:hover {{
                    background-color: {Color.CARD_HOVER};
                }}
            """
        return f"""
            _AssetRow {{
                background-color: transparent;
                border: none;
                border-radius: 2px;
            }}
            _AssetRow:hover {{
                background-color: {Color.CARD_HOVER};
            }}
        """

    @classmethod
    def shot_item(cls, *, selected: bool = False) -> str:
        """Shot list item row."""
        if selected:
            return f"""
                _ShotItem {{
                    background-color: {Color.SELECTED};
                    border: none;
                    border-radius: 2px;
                }}
            """
        return f"""
            _ShotItem {{
                background-color: transparent;
                border: none;
                border-radius: 2px;
            }}
            _ShotItem:hover {{
                background-color: {Color.CARD_HOVER};
            }}
        """

    # ── Cards / Panels ────────────────────────────────────────

    @classmethod
    def card(cls) -> str:
        """Default card / panel container."""
        return f"""
            QFrame {{
                background-color: {Color.WINDOW};
                border: 1px solid {Color.BORDER};
                border-radius: 6px;
            }}
            QFrame:hover {{
                border: 1px solid {Color.BORDER_HOVER};
            }}
        """

    @classmethod
    def panel(cls) -> str:
        """Dark panel background (sidebar, asset browser, detail panel).

        Uses descendant selector so child widgets inherit the dark background
        from the panel, overriding the master stylesheet's lighter WINDOW bg.
        Widgets with their own explicit stylesheets (combo, line edit, etc.)
        are not affected — their own QSS rules take higher specificity.
        """
        return f"""
            QWidget#panel, QWidget#panel QWidget {{
                background-color: {Color.PANEL};
            }}
        """

    @classmethod
    def detail_panel(cls) -> str:
        """Asset detail panel."""
        return f"""
            QFrame#detailPanel {{
                background-color: {Color.SURFACE};
                border: 1px solid {Color.BORDER};
                border-radius: 4px;
            }}
        """

    # ── Dividers ──────────────────────────────────────────────

    @classmethod
    def h_divider(cls) -> str:
        """Horizontal line separator."""
        return f"""
            QFrame {{
                color: {Color.DIVIDER};
                background-color: {Color.DIVIDER};
                border: none;
                max-height: 1px;
            }}
        """

    @classmethod
    def v_divider(cls) -> str:
        """Vertical line separator."""
        return f"""
            QFrame {{
                color: {Color.DIVIDER};
                background-color: {Color.DIVIDER};
                border: none;
                max-width: 1px;
            }}
        """

    # ── Dialogs ───────────────────────────────────────────────

    @classmethod
    def dialog_base(cls) -> str:
        """Base QDialog background."""
        return f"""
            QDialog {{
                background-color: {Color.WINDOW};
                border: 1px solid {Color.BORDER};
                border-radius: 6px;
            }}
        """

    @classmethod
    def group_box(cls) -> str:
        """QGroupBox."""
        return f"""
            QGroupBox {{
                font-size: {FontSize.BODY};
                font-weight: 700;
                color: {Color.TEXT_TITLE};
                border: 1px solid {Color.BORDER};
                border-radius: 6px;
                margin-top: 12px;
                padding: 16px 12px 8px;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px;
            }}
        """

    # ── Tab Widget ────────────────────────────────────────────

    @classmethod
    def tab_widget(cls) -> str:
        """QTabWidget with dark tabs."""
        return f"""
            QTabWidget::pane {{
                background-color: {Color.SURFACE};
                border: 1px solid {Color.BORDER};
                border-radius: 4px;
                padding: 8px;
            }}
            QTabBar::tab {{
                background-color: {Color.PANEL};
                color: {Color.TEXT_MUTED};
                border: 1px solid {Color.BORDER};
                border-bottom: none;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                padding: 6px 14px;
                font-size: {FontSize.BODY};
                margin-right: 2px;
            }}
            QTabBar::tab:selected {{
                background-color: {Color.SURFACE};
                color: {Color.TEXT_TITLE};
                font-weight: 700;
            }}
            QTabBar::tab:hover:!selected {{
                background-color: {Color.BTN_NORMAL};
                color: {Color.TEXT_PRIMARY};
            }}
        """

    # ── ToolTips ──────────────────────────────────────────────

    @classmethod
    def tooltip(cls) -> str:
        """Global tooltip styling."""
        return f"""
            QToolTip {{
                background-color: {Color.SURFACE};
                color: {Color.TEXT_PRIMARY};
                border: 1px solid {Color.BORDER};
                border-radius: 4px;
                padding: 4px 8px;
                font-size: {FontSize.SMALL};
            }}
        """

    # ── Status Bar ────────────────────────────────────────────

    @classmethod
    def status_bar(cls) -> str:
        """MainWindow status bar."""
        return f"""
            QStatusBar {{
                background-color: {Color.PANEL};
                border-top: 1px solid {Color.BORDER};
                color: {Color.TEXT_MUTED};
                font-size: {FontSize.SMALL};
                padding: 2px 8px;
            }}
        """

    # ── Menu ──────────────────────────────────────────────────

    @classmethod
    def menu_bar(cls) -> str:
        """QMenuBar (DCC menu integration)."""
        return f"""
            QMenuBar {{
                background-color: {Color.PANEL};
                color: {Color.TEXT_PRIMARY};
                border-bottom: 1px solid {Color.BORDER};
                font-size: {FontSize.BODY};
            }}
            QMenuBar::item:selected {{
                background-color: {Color.BTN_HOVER};
            }}
            QMenu {{
                background-color: {Color.WINDOW};
                color: {Color.TEXT_PRIMARY};
                border: 1px solid {Color.BORDER};
                padding: 4px;
            }}
            QMenu::item {{
                padding: 6px 24px;
                border-radius: 3px;
            }}
            QMenu::item:selected {{
                background-color: {Color.ACCENT};
                color: {Color.TEXT_SELECTED};
            }}
            QMenu::separator {{
                height: 1px;
                background: {Color.BORDER};
                margin: 4px 8px;
            }}
        """

    # ── Splitter ──────────────────────────────────────────────

    @classmethod
    def splitter(cls) -> str:
        """QSplitter handle."""
        return f"""
            QSplitter::handle {{
                background-color: {Color.BORDER};
            }}
            QSplitter::handle:horizontal {{
                width: 1px;
            }}
            QSplitter::handle:vertical {{
                height: 1px;
            }}
            QSplitter::handle:hover {{
                background-color: {Color.BORDER_HOVER};
            }}
        """

    # ── Progress Bar ──────────────────────────────────────────

    @classmethod
    def progress_bar(cls) -> str:
        """QProgressBar."""
        return f"""
            QProgressBar {{
                background-color: {Color.PANEL};
                border: 1px solid {Color.BORDER};
                border-radius: 4px;
                text-align: center;
                font-size: {FontSize.SMALL};
                color: {Color.TEXT_PRIMARY};
                height: 18px;
            }}
            QProgressBar::chunk {{
                background-color: {Color.ACCENT};
                border-radius: 3px;
            }}
        """


# ──────────────────────────────────────────────────────────────
# Global Master Stylesheet
# ──────────────────────────────────────────────────────────────


def master_stylesheet() -> str:
    """Return the global QSS to be set on ``QApplication``.

    This covers base widget classes that should look consistent across
    the entire application. Widget-specific overrides should use the
    ``Styles`` factory methods for targeted ``setStyleSheet()`` calls.
    """
    parts = [
        # ── Base ──
        f"""
        QWidget {{
            background-color: {Color.WINDOW};
            color: {Color.TEXT_PRIMARY};
            font-size: {FontSize.BODY};
        }}
        """,
        Styles.scroll_bar(),
        Styles.tooltip(),
        Styles.menu_bar(),
        Styles.splitter(),
        f"""
        QToolButton {{
            border: none;
            background: transparent;
            color: {Color.TEXT_PRIMARY};
        }}
        QToolButton:hover {{
            background: {Color.BTN_NORMAL};
            border-radius: 4px;
        }}
        """,
        f"""
        QCheckBox {{
            color: {Color.TEXT_PRIMARY};
            font-size: {FontSize.BODY};
            spacing: 6px;
        }}
        QCheckBox::indicator {{
            width: 14px;
            height: 14px;
            border: 1px solid {Color.BORDER};
            border-radius: 3px;
            background: {Color.PANEL};
        }}
        QCheckBox::indicator:checked {{
            background: {Color.ACCENT};
            border: 1px solid {Color.ACCENT};
        }}
        """,
        f"""
        QRadioButton {{
            color: {Color.TEXT_PRIMARY};
            font-size: {FontSize.BODY};
            spacing: 6px;
        }}
        QRadioButton::indicator {{
            width: 14px;
            height: 14px;
            border: 1px solid {Color.BORDER};
            border-radius: 7px;
            background: {Color.PANEL};
        }}
        QRadioButton::indicator:checked {{
            background: {Color.ACCENT};
            border: 1px solid {Color.ACCENT};
        }}
        """,
        f"""
        QSpinBox, QDoubleSpinBox {{
            background-color: {Color.PANEL};
            color: {Color.TEXT_PRIMARY};
            border: 1px solid {Color.BORDER};
            border-radius: 4px;
            padding: 3px 6px;
            font-size: {FontSize.BODY};
        }}
        QSpinBox:focus, QDoubleSpinBox:focus {{
            border: 1px solid {Color.BORDER_ACCENT};
        }}
        """,
        Styles.status_bar(),
    ]

    return "\n".join(parts)


# ──────────────────────────────────────────────────────────────
# Convenience alias
# ──────────────────────────────────────────────────────────────

__all__ = [
    "Color",
    "FontSize",
    "Styles",
    "master_stylesheet",
]
