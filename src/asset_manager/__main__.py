"""Asset Manager CLI entry point.

Usage:
    python -m asset_manager
    python -m asset_manager --version
    python -m asset_manager --info
"""

from __future__ import annotations

import argparse
import os
import sys

from . import __version__

# ──────────────────────────────────────────────────────────────
# DCC detection helpers (lightweight, no heavy imports)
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
    # Check by env hint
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


def main(argv: list[str] | None = None) -> int:
    """Main entry point.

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

    # No arguments → show brief banner
    if not any(vars(args).values()):
        dcc = _detect_dcc()
        if dcc:
            print(f"Asset Manager v{__version__} — running inside {dcc}")
            print("Launch UI via DCC menu or use --help for CLI options.")
        else:
            print(f"Asset Manager v{__version__} — standalone mode")
            print("Use --info for environment details or --help for options.")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
