"""Houdini DCC plugin — Asset Manager integration for SideFX Houdini."""

from __future__ import annotations

import os
from typing import Optional

from asset_manager.plugins.base import (
    DCCPluginInterface,
    SceneInfo,
    ImportMode,
)


class HoudiniPlugin(DCCPluginInterface):
    """Asset Manager plugin for SideFX Houdini.

    All ``hou`` module imports are deferred to method bodies so
    this module can be imported outside of Houdini (e.g. for
    syntax checking or plugin registry discovery).
    """

    # ── Identification ──────────────────────────────────────

    @property
    def name(self) -> str:
        return "houdini"

    @property
    def version(self) -> str:
        try:
            import hou
            return hou.applicationVersionString()
        except ImportError:
            return "unknown"

    # ── Availability ────────────────────────────────────────

    def is_available(self) -> bool:
        try:
            import hou  # noqa: F401
            return True
        except ImportError:
            return False

    # ── Menu & UI ───────────────────────────────────────────

    def register_menu(self) -> None:
        """Add Asset Manager as a shelf tool.

        This is called from the 123.py startup script.
        Creates a shelf tab named 'Asset Manager' with a 'Browse' tool.
        """
        import hou

        shelf = hou.shelves.shelves().get("asset_manager")
        if shelf is None:
            shelf = hou.shelves.newShelf(
                name="asset_manager",
                label="Asset Manager",
            )

        # Check if tool already exists
        existing = shelf.tools().get("am_browse")
        if existing is not None:
            return

        # Create the launch tool
        tool = hou.shelves.newTool(name="am_browse")
        tool.setLabel("Browse Assets...")
        tool.setScript(
            "from asset_manager.plugins.houdini.plugin import HoudiniPlugin\n"
            "plugin = HoudiniPlugin()\n"
            "plugin.launch_ui()\n"
        )
        tool.setIcon("MISC_python")
        shelf.setTools([tool])

    def launch_ui(self, parent=None) -> None:
        """Launch the Asset Manager main window inside Houdini."""
        from asset_manager.core.models.context import VFXContext
        from asset_manager.ui.main_window import MainWindow
        from asset_manager.ui.qt_compat import QtWidgets

        ctx = VFXContext.from_env()

        # Use Houdini's main window as Qt parent
        qt_parent = None
        try:
            import hou
            qt_parent = hou.qt.mainWindow()
        except (ImportError, AttributeError):
            pass

        self._window = MainWindow(context=ctx, parent=qt_parent)
        self._window.show()
        self._window.raise_()

    # ── Scene operations ───────────────────────────────────

    def get_scene_info(self) -> SceneInfo:
        try:
            import hou
        except ImportError:
            return SceneInfo()

        hip = hou.hipFile
        file_path = hip.name() if hip.name() != "untitled.hip" else None

        try:
            start, end = hou.playbar.playbackRange()
            start, end = int(start), int(end)
        except Exception:
            start, end = 1001, 1100

        try:
            fps = hou.fps()
        except Exception:
            fps = 24.0

        return SceneInfo(
            file_path=file_path,
            is_modified=hip.hasUnsavedChanges(),
            frame_start=start,
            frame_end=end,
            fps=fps,
        )

    def import_asset(self, asset_path: str,
                     mode: ImportMode = ImportMode.IMPORT,
                     options: dict | None = None) -> bool:
        import hou

        try:
            if not os.path.exists(asset_path):
                self.show_message(f"File not found: {asset_path}", level="error")
                return False

            ext = asset_path.lower().rsplit(".", 1)[-1] if "." in asset_path else ""
            basename = os.path.basename(asset_path)
            # Node names carry the stem only: Houdini tolerates dots, but
            # "AM_teapot_v002.usd" reads as a filename in the network view.
            stem = os.path.splitext(basename)[0]

            # ── Houdini scene files ──
            if ext in ("hip", "hiplc", "hipnc"):
                if mode == ImportMode.OPEN:
                    hou.hipFile.load(asset_path)
                else:
                    hou.hipFile.merge(asset_path)
                return True

            # ── FBX ──
            if ext == "fbx":
                hou.hipFile.importFBX(asset_path)
                return True

            # ── Geometry / volume nodes (obj context) ──
            obj = hou.node("/obj")

            if ext in ("bgeo", "bgeo.sc", "obj"):
                geo = obj.createNode("geo", node_name=f"AM_{stem}")
                file_node = geo.createNode("file")
                file_node.parm("file").set(asset_path)
                file_node.parm("display").set(1)
                return True

            if ext == "abc":
                alembic = obj.createNode("alembic", node_name=f"AM_{stem}")
                alembic.parm("fileName").set(asset_path)
                return True

            if ext == "vdb":
                vol = obj.createNode("geo", node_name=f"AM_{stem}")
                vdb_import = vol.createNode("volume")
                vdb_import.parm("file").set(asset_path)
                vdb_import.parm("display").set(1)
                return True

            # ── USD (LOPs context) ──
            if ext in ("usd", "usda", "usdc", "usdz"):
                stage = hou.node("/stage")
                if stage is None:
                    stage = obj.createNode("lopnet", node_name="stage")
                usd_import = stage.createNode("sublayer", node_name=f"AM_{stem}")
                usd_import.parm("filepath1").set(asset_path)
                return True

            # ── Images (COPs context) ──
            if ext in ("exr", "png", "jpg", "jpeg", "tif", "tiff", "mov"):
                cop = hou.node("/img")
                if cop is None:
                    cop = obj.createNode("img", node_name="img1")
                img_net = cop.createNode("cop2net", node_name=f"AM_{stem}")
                file_cop = img_net.createNode("file")
                file_cop.parm("filename1").set(asset_path)
                file_cop.parm("display").set(1)
                return True

            self.show_message(
                f"Unsupported file format: .{ext}", level="warning")
            return False

        except Exception as e:
            self.show_message(f"Import failed: {e}", level="error")
            return False

    def get_supported_extensions(self) -> list[str]:
        return [
            ".hip", ".hiplc", ".hipnc",
            ".bgeo", ".bgeo.sc",
            ".abc",
            ".fbx",
            ".usd", ".usda", ".usdc", ".usdz",
            ".vdb",
            ".obj",
            ".exr", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".mov",
        ]

    # ── Convenience ─────────────────────────────────────────

    def show_message(self, message: str, title: str = "Asset Manager",
                     level: str = "info") -> None:
        import hou

        severity = {
            "info": hou.severityType.ImportantMessage,
            "warning": hou.severityType.Warning,
            "error": hou.severityType.Error,
        }.get(level, hou.severityType.ImportantMessage)

        hou.ui.displayMessage(message, title=title, severity=severity)
