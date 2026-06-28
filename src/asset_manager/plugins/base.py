"""DCC plugin interface — all DCC adapters must implement this."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class ImportMode(str, Enum):
    """How to bring an asset into the current scene."""

    REFERENCE = "reference"  # external reference / XRef
    IMPORT = "import"        # full import
    OPEN = "open"            # open as a new scene


@dataclass
class SceneInfo:
    """Information about the currently open scene in the DCC."""

    file_path: Optional[str] = None
    is_modified: bool = False
    frame_start: int = 1001
    frame_end: int = 1100
    fps: float = 24.0


class DCCPluginInterface(ABC):
    """Abstract base for all DCC plugins.

    Each DCC (Nuke, Houdini, Maya) provides its own implementation.
    """

    # ── Identification ──────────────────────────────────────

    @property
    @abstractmethod
    def name(self) -> str:
        """DCC name, e.g. 'nuke', 'houdini', 'maya'."""
        ...

    @property
    @abstractmethod
    def version(self) -> str:
        """DCC version string, e.g. '14.0', '20.5', '2024'."""
        ...

    # ── Availability ────────────────────────────────────────

    @abstractmethod
    def is_available(self) -> bool:
        """Check if we're running inside this DCC environment."""
        ...

    # ── Menu & UI ───────────────────────────────────────────

    @abstractmethod
    def register_menu(self) -> None:
        """Register Asset Manager menu item in the DCC."""
        ...

    @abstractmethod
    def launch_ui(self, parent=None) -> None:
        """Launch the Asset Manager UI (lazy-loaded)."""
        ...

    # ── Scene operations ───────────────────────────────────

    @abstractmethod
    def get_scene_info(self) -> SceneInfo:
        """Get current scene info."""
        ...

    @abstractmethod
    def import_asset(self, asset_path: str,
                     mode: ImportMode = ImportMode.IMPORT,
                     options: dict | None = None) -> bool:
        """Import/reference an asset into the current scene."""
        ...

    @abstractmethod
    def get_supported_extensions(self) -> list[str]:
        """File extensions this DCC can handle, e.g. ['.nk', '.mov']."""
        ...

    # ── Convenience ─────────────────────────────────────────

    @abstractmethod
    def show_message(self, message: str, title: str = "Asset Manager",
                     level: str = "info") -> None:
        """Show a message dialog inside the DCC."""
        ...
