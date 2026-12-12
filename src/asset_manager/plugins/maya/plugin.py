"""Maya DCC plugin — Asset Manager integration for Autodesk Maya."""

from __future__ import annotations

import os
from typing import Optional

from asset_manager.plugins.base import (
    DCCPluginInterface,
    SceneInfo,
    ImportMode,
)

# ── fps unit mapping ─────────────────────────────────────
_FPS_MAP: dict[str, float] = {
    "game": 15.0,
    "film": 24.0,
    "pal": 25.0,
    "ntsc": 30.0,
    "show": 48.0,
    "palf": 50.0,
    "ntscf": 60.0,
}


class MayaPlugin(DCCPluginInterface):
    """Asset Manager plugin for Autodesk Maya.

    All ``maya`` module imports are deferred to method bodies so
    this module can be imported outside of Maya (e.g. for syntax
    checking or plugin registry discovery).
    """

    # ── Identification ──────────────────────────────────────

    @property
    def name(self) -> str:
        return "maya"

    @property
    def version(self) -> str:
        try:
            import maya.cmds as cmds
            return str(cmds.about(version=True))
        except ImportError:
            return "unknown"

    # ── Availability ────────────────────────────────────────

    def is_available(self) -> bool:
        try:
            import maya.cmds  # noqa: F401
            return True
        except ImportError:
            return False

    # ── Menu & UI ───────────────────────────────────────────

    def register_menu(self) -> str:
        """Add 'Asset Manager' item under 'Y Pipeline' menu.

        Expected parent menu internal name is ``y_pipeline_menu``
        (as built by ``y_pipeline_menu.menu.build()``).  If the menu
        doesn't exist, create it first as a fallback.
        """
        import maya.cmds as cmds

        menu_name = "y_pipeline_menu"
        menu_label = "Y Pipeline"
        item_label = "Asset Manager"

        # Ensure the parent menu exists
        if not cmds.menu(menu_name, exists=True):
            from maya import mel
            try:
                main_window = mel.eval("$tmp = $gMainWindow")
            except RuntimeError:
                # No main window yet. ``userSetup.py`` runs before Maya builds
                # one, and creating the menu then is what used to break startup
                # (2026-11-29). The caller defers registration with
                # ``evalDeferred``; if the window is still missing, leaving the
                # menu to ``y_bootstrap`` is better than raising.
                print("[asset-manager] no Maya main window yet — menu skipped")
                return "no main window yet"
            cmds.menu(
                menu_name,
                label=menu_label,
                parent=main_window,
                tearOff=True,
            )

        # Check for existing item to avoid duplicates
        existing = cmds.menuItem(item_label, query=True, exists=True)
        if existing:
            return

        cmds.menuItem(
            item_label,
            parent=menu_name,
            command=self._launch_callback,
        )

    def _launch_callback(self, *_args) -> None:
        """Menu item callback — triggers UI launch."""
        self.launch_ui()

    def launch_ui(self, parent=None) -> None:
        """Launch the Asset Manager main window inside Maya."""
        from asset_manager.core.models.context import VFXContext
        from asset_manager.ui.main_window import MainWindow

        ctx = VFXContext.from_env()

        # Use Maya's main window as Qt parent
        qt_parent = parent
        if qt_parent is None:
            try:
                import maya.OpenMayaUI as omui
                import shiboken6
                from PySide6 import QtWidgets

                ptr = omui.MQtUtil.mainWindow()
                if ptr is not None:
                    qt_parent = shiboken6.wrapInstance(
                        int(ptr), QtWidgets.QWidget
                    )
            except ImportError:
                pass

        self._window = MainWindow(context=ctx, parent=qt_parent)
        self._window.show()
        self._window.raise_()

    # ── Scene operations ───────────────────────────────────

    def get_scene_info(self) -> SceneInfo:
        try:
            import maya.cmds as cmds
        except ImportError:
            return SceneInfo()

        file_path = cmds.file(query=True, sceneName=True)

        try:
            min_time = cmds.playbackOptions(query=True, minTime=True)
            max_time = cmds.playbackOptions(query=True, maxTime=True)
            frame_start = int(min_time)
            frame_end = int(max_time)
        except Exception:
            frame_start, frame_end = 1001, 1100

        try:
            unit = cmds.currentUnit(query=True, time=True)
            fps = _FPS_MAP.get(unit, 24.0)
        except Exception:
            fps = 24.0

        return SceneInfo(
            file_path=file_path if file_path else None,
            is_modified=cmds.file(query=True, modified=True),
            frame_start=frame_start,
            frame_end=frame_end,
            fps=fps,
        )

    def import_asset(self, asset_path: str,
                     mode: ImportMode = ImportMode.IMPORT,
                     options: dict | None = None) -> bool:
        import maya.cmds as cmds

        try:
            if not os.path.exists(asset_path):
                self.show_message(
                    f"File not found: {asset_path}", level="error"
                )
                return False

            ext = os.path.splitext(asset_path)[1].lower()

            # ── Native Maya files (.ma / .mb) ───────────────
            if ext in (".ma", ".mb"):
                if mode == ImportMode.OPEN:
                    cmds.file(asset_path, open=True, force=True)
                elif mode == ImportMode.REFERENCE:
                    cmds.file(asset_path, reference=True)
                else:
                    cmds.file(asset_path, i=True)
                return True

            # ── FBX ─────────────────────────────────────────
            if ext == ".fbx":
                self._ensure_plugin("fbxmaya")
                cmds.file(asset_path, i=True, type="FBX")
                return True

            # ── Alembic ─────────────────────────────────────
            if ext == ".abc":
                self._ensure_plugin("AbcImport")
                cmds.AbcImport(asset_path, mode="import")
                return True

            # ── OBJ ─────────────────────────────────────────
            if ext == ".obj":
                self._ensure_plugin("objExport")
                cmds.file(asset_path, i=True, type="OBJ")
                return True

            # ── USD ─────────────────────────────────────────
            if ext in (".usd", ".usda", ".usdc", ".usdz"):
                self._ensure_plugin("mayaUsdPlugin")
                cmds.file(asset_path, i=True, type="USD Import")
                return True

            self.show_message(
                f"Unsupported file format: {ext}", level="warning"
            )
            return False

        except Exception as e:
            self.show_message(f"Import failed: {e}", level="error")
            return False

    def get_supported_extensions(self) -> list[str]:
        return [
            ".ma", ".mb",
            ".fbx",
            ".abc",
            ".obj",
            ".usd", ".usda", ".usdc", ".usdz",
        ]

    # ── Convenience ─────────────────────────────────────────

    def show_message(self, message: str, title: str = "Asset Manager",
                     level: str = "info") -> None:
        import maya.cmds as cmds

        icon_map = {
            "info": "information",
            "warning": "warning",
            "error": "critical",
        }
        icon = icon_map.get(level, "information")

        cmds.confirmDialog(
            title=title,
            message=message,
            button=["OK"],
            defaultButton="OK",
            icon=icon,
        )

    # ── Helpers ─────────────────────────────────────────────

    @staticmethod
    def _ensure_plugin(plugin_name: str) -> None:
        """Load a Maya plugin if not already loaded."""
        import maya.cmds as cmds

        if not cmds.pluginInfo(plugin_name, query=True, loaded=True):
            cmds.loadPlugin(plugin_name)
