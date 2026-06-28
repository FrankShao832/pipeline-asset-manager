#!/usr/bin/env python
"""Asset Manager — root entry point.

Usage:
    python main.py              # Launch UI
    python main.py --info       # Show environment info
    python main.py --version    # Show version
    python main.py --help       # Show help
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# ── Ensure src/ is on sys.path ────────────────────────────────
ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if SRC.exists() and str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

# Now absolute imports work
from asset_manager import __version__  # noqa: E402

# ──────────────────────────────────────────────────────────────
# DCC detection helpers
# ──────────────────────────────────────────────────────────────

DCC_NAMES: dict[str, str] = {
    "houdini": "hou",
    "maya": "mayapy",
    "nuke": "nuke",
}


def _detect_dcc() -> str | None:
    """Detect if running inside a DCC environment."""
    for name, mod in DCC_NAMES.items():
        if mod in sys.modules or os.getenv(f"AM_{name.upper()}_ACTIVE"):
            return name
    dcc_type = os.getenv("AM_DCC_TYPE")
    if dcc_type and dcc_type in DCC_NAMES:
        return dcc_type
    return None


def _print_info() -> None:
    """Print environment information."""
    dcc = _detect_dcc()

    print(f"Asset Manager v{__version__}")
    print(f"  Python:      {sys.version.split()[0]}")
    print(f"  Platform:    {sys.platform}")
    print(f"  DCC:         {dcc or 'standalone'}")

    project_root = os.getenv("PROJECT_ROOT")
    show = os.getenv("SHOW")
    if project_root:
        print(f"  Project:     {project_root}")
    if show:
        seq = os.getenv("SEQ", "")
        shot = os.getenv("SHOT", "")
        context = f"{show}/{seq}/{shot}".rstrip("/")
        print(f"  Context:     {context}")

    print(f"  Debug:       {os.getenv('DEBUG', 'false')}")


# ──────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser."""
    parser = argparse.ArgumentParser(
        prog="asset-manager",
        description="VFX Pipeline Asset Management System — Multi-DCC Support",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Environment variables:\n"
            "  PROJECT_ROOT       Project root directory\n"
            "  PUBLISH_ROOT       Asset publish root\n"
            "  SHOW / SEQ / SHOT  Project context\n"
            "  AM_DCC_TYPE        DCC type hint (houdini/maya/nuke)\n"
            "\nSee plan/asset_manager_rebuild.md for full documentation."
        ),
    )

    parser.add_argument(
        "--version",
        "-V",
        action="version",
        version=f"%(prog)s {__version__}",
        help="Show version and exit",
    )

    parser.add_argument(
        "--info",
        action="store_true",
        help="Show environment information",
    )

    parser.add_argument(
        "--dcc",
        choices=("houdini", "maya", "nuke"),
        help="Target DCC (overrides AM_DCC_TYPE)",
    )

    return parser


# ──────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────


def main(argv: list[str] | None = None) -> int:
    """Main entry point.

    Default behaviour is to launch the Asset Manager UI.
    Use ``--info`` or ``--version`` for non-interactive output.

    Args:
        argv: Command-line arguments (defaults to sys.argv[1:]).

    Returns:
        Exit code (0 for success).
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.info:
        _print_info()
        return 0

    # Default: launch UI
    from asset_manager.ui.main_window import run_standalone

    run_standalone()
    return 0


if __name__ == "__main__":
    sys.exit(main())
