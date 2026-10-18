"""VFX project context — injected by the launcher via environment variables.

Flow:
    Launcher → sets env vars → starts DCC
    → DCC loads Asset Manager plugin → reads env vars → VFXContext
    → UI auto-selects show/seq/shot based on context
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class DCCType(str, Enum):
    """Supported DCC applications."""

    HOUDINI = "houdini"
    MAYA = "maya"
    NUKE = "nuke"

    @classmethod
    def from_env(cls) -> Optional["DCCType"]:
        """Detect DCC type from AM_DCC_TYPE env var or by checking process."""
        raw = os.getenv("AM_DCC_TYPE", "").strip().lower()
        if raw in ("houdini", "maya", "nuke"):
            return cls(raw)
        return None


@dataclass
class VFXContext:
    """VFX project context — everything needed to locate a shot's assets."""

    # ── Core fields (set by launcher) ────────────────────────
    project_root: str = ""
    publish_root: str = ""
    show: str = ""
    sequence: str = ""
    shot: str = ""

    # ── Optional extras ─────────────────────────────────────
    dcc_type: Optional[DCCType] = None

    # ── Env var names ───────────────────────────────────────
    ENV_PROJECT_ROOT: str = field(default="PROJECT_ROOT", init=False)
    ENV_PUBLISH_ROOT: str = field(default="PUBLISH_ROOT", init=False)
    ENV_SHOW: str = field(default="SHOW", init=False)
    ENV_SEQ: str = field(default="SEQ", init=False)
    ENV_SHOT: str = field(default="SHOT", init=False)
    ENV_DCC_TYPE: str = field(default="AM_DCC_TYPE", init=False)

    # ── Factory ─────────────────────────────────────────────

    @classmethod
    def from_env(cls) -> "VFXContext":
        """Build context from environment variables.

        Reads the standard launcher-injected env vars:
            PROJECT_ROOT, PUBLISH_ROOT, SHOW, SEQ, SHOT, AM_DCC_TYPE
        """
        return cls(
            project_root=os.getenv("PROJECT_ROOT", ""),
            publish_root=os.getenv("PUBLISH_ROOT", ""),
            show=os.getenv("SHOW", ""),
            sequence=os.getenv("SEQ", ""),
            shot=os.getenv("SHOT", ""),
            dcc_type=DCCType.from_env(),
        )

    # ── Properties ──────────────────────────────────────────

    @property
    def is_valid(self) -> bool:
        """Context is usable if at least show is set."""
        return bool(self.show)

    @property
    def has_dcc(self) -> bool:
        return self.dcc_type is not None

    @property
    def dcc_name(self) -> str:
        return self.dcc_type.value if self.dcc_type else "standalone"

    @property
    def asset_search_path(self) -> str:
        """Path pattern for searching published assets."""
        parts = [self.publish_root, self.show]
        if self.sequence:
            parts.append(self.sequence)
        if self.shot:
            parts.append(self.shot)
        return "/".join(p for p in parts if p)

    def __str__(self) -> str:
        parts = [f"show={self.show}"]
        if self.sequence:
            parts.append(f"seq={self.sequence}")
        if self.shot:
            parts.append(f"shot={self.shot}")
        parts.append(f"dcc={self.dcc_name}")
        return f"VFXContext({' › '.join(parts)})"
