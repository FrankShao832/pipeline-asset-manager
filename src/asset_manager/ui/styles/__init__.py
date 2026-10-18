"""UI styles and themes.

Usage:

    # Apply global master stylesheet at app startup:
    from asset_manager.ui.styles.theme import master_stylesheet
    app.setStyleSheet(master_stylesheet())

    # Use constants and QSS builders per-widget:
    from asset_manager.ui.styles.theme import Color, FontSize, Styles
    label.setStyleSheet(f"color: {Color.TEXT_TITLE}; font-size: {FontSize.TITLE};")
    widget.setStyleSheet(Styles.card())
"""

from asset_manager.ui.styles.theme import Color, FontSize, Styles, master_stylesheet

__all__ = [
    "Color",
    "FontSize",
    "Styles",
    "master_stylesheet",
]
