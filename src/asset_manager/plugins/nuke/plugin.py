"""Nuke DCC plugin — Asset Manager integration for Foundry Nuke."""

from __future__ import annotations

import os
from typing import Optional

from asset_manager.plugins.base import (
    DCCPluginInterface,
    SceneInfo,
    ImportMode,
)


class NukePlugin(DCCPluginInterface):
    """Asset Manager plugin for The Foundry Nuke."""

    # ── Identification ──────────────────────────────────────

    @property
    def name(self) -> str:
        return "nuke"

    @property
    def version(self) -> str:
        try:
            import nuke
            return nuke.NUKE_VERSION_STRING
        except ImportError:
            return "unknown"

    # ── Availability ────────────────────────────────────────

    def is_available(self) -> bool:
        try:
            import nuke  # noqa: F401
            return True
        except ImportError:
            return False

    # ── Menu & UI ───────────────────────────────────────────

    def register_menu(self) -> None:
        """Add Asset Manager menu items to Nuke's toolbar."""
        import nuke

        toolbar = nuke.menu("Nodes")
        am_menu = toolbar.addMenu("Asset Manager")
        am_menu.addCommand("Browse Assets...", self._browse_callback)
        am_menu.addCommand("Import Selected Asset", self._import_callback)
        am_menu.addSeparator()
        am_menu.addCommand("About Asset Manager", self._about_callback)

    def _browse_callback(self) -> None:
        self.launch_ui()

    def _import_callback(self) -> None:
        """Quick import from clipboard path — placeholder for now."""
        self.show_message("Select an asset in the Asset Manager to import.",
                          level="info")

    def _about_callback(self) -> None:
        from asset_manager import __version__
        self.show_message(
            f"Asset Manager v{__version__}\n"
            "Multi-DCC VFX Pipeline Asset Management\n"
            "https://github.com/your-org/asset-manager",
            title="About Asset Manager",
        )

    def launch_ui(self, parent=None) -> None:
        """Launch the Asset Manager main window inside Nuke."""
        from asset_manager.core.models.context import VFXContext
        from asset_manager.ui.main_window import MainWindow
        from asset_manager.ui.qt_compat import QtWidgets

        # Read context from launcher-injected env vars
        ctx = VFXContext.from_env()

        # Try to use Nuke's main window as Qt parent
        qt_parent = None

        self._window = MainWindow(context=ctx, parent=qt_parent)
        self._window.show()
        self._window.raise_()

    # ── Scene operations ───────────────────────────────────

    def get_scene_info(self) -> SceneInfo:
        import nuke

        root = nuke.root()
        file_path = root.name() if root.name() != "Root" else None
        return SceneInfo(
            file_path=file_path,
            is_modified=nuke.modified(),
            frame_start=int(root.firstFrame()),
            frame_end=int(root.lastFrame()),
            fps=root.fps(),
        )

    def import_asset(self, asset_path: str,
                     mode: ImportMode = ImportMode.IMPORT,
                     options: dict | None = None) -> bool:
        import nuke

        try:
            ext = asset_path.lower().rsplit(".", 1)[-1] if "." in asset_path else ""

            if ext == "nk":
                # Paste a Nuke script
                nuke.nodePaste(asset_path)
            elif ext in ("exr", "mov", "png", "jpg", "jpeg", "tif", "tiff", "dpx"):
                # Create a Read node
                read = nuke.createNode("Read")
                read["file"].setValue(asset_path)
                read["name"].setValue(f"AM_{os.path.basename(asset_path)}")
            else:
                self.show_message(f"Unsupported file format: .{ext}", level="warning")
                return False

            return True
        except Exception as e:
            self.show_message(f"Import failed: {e}", level="error")
            return False

    def get_supported_extensions(self) -> list[str]:
        return [".nk", ".exr", ".mov", ".png", ".jpg", ".jpeg",
                ".tif", ".tiff", ".dpx", ".cin", ".sgi"]

    # ── Convenience ─────────────────────────────────────────

    def show_message(self, message: str, title: str = "Asset Manager",
                     level: str = "info") -> None:
        import nuke

        icon = {"info": "i", "warning": "!", "error": "X"}.get(level, "i")
        nuke.message(f"[{icon}] {title}\n\n{message}")
