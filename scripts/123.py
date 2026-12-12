# 123.py — Houdini startup hook for Asset Manager (alternative to Y Pipeline menu).
#
# Houdini executes this file on application startup, once per session, via
# exec() — which means **there is no `__file__` and no `__name__`** here. Any
# path we need has to come from `hou.expandString()` or from an env var.
# (Verified the hard way: `os.path.abspath(__file__)` raises NameError.)
#
# Deployment:
#   cp <asset_manager>/scripts/123.py \
#      ~/Library/Preferences/houdini/<version>/scripts/123.py
#
# The primary entry point is the site menu (y_pipeline repo,
# `Y Pipeline ▸ Y Asset Manager`), which opens the window in-process itself.
# This file is for sessions that have no such menu: it registers a shelf tool
# "Asset Manager ▸ Browse Assets..." that does the same thing.

import os
import sys
import traceback

ENV_ROOT = "AM_PIPELINE_ROOT"
DEFAULT_ROOT = "/Volumes/Development/tools/pipeline/asset_manager"


def _expand(var):
    """``$VAR`` → path, without the deprecated ``hou.expandString``."""
    import hou

    try:
        return hou.text.expandString(var)
    except AttributeError:  # Houdini < 20
        return hou.expandString(var)

def _is_root(path):
    return bool(path) and os.path.isfile(
        os.path.join(path, "src", "asset_manager", "__init__.py")
    )


def _scripts_dir():
    """Where this file lives, without relying on `__file__`."""
    pref = _expand("$HOUDINI_USER_PREF_DIR") or ""
    return os.path.join(pref, "scripts")


def _find_root(scripts_dir):
    candidates = [os.environ.get(ENV_ROOT, "").strip()]
    # Running from the checkout: <root>/scripts/123.py -> walk up.
    here = scripts_dir
    for _ in range(3):
        candidates.append(os.path.dirname(here))
        here = os.path.dirname(here)
    candidates.append(DEFAULT_ROOT)

    for candidate in candidates:
        candidate = os.path.abspath(os.path.expanduser(candidate)) if candidate else ""
        if _is_root(candidate):
            return candidate
    return None


def main():
    import hou

    scripts_dir = _scripts_dir()

    root = _find_root(scripts_dir)
    if root is None:
        print(
            "[asset-manager] checkout not found — set {} or edit DEFAULT_ROOT".format(
                ENV_ROOT
            )
        )
        return

    src = os.path.join(root, "src")
    if src not in sys.path:
        sys.path.insert(0, src)

    # Houdini's Python has neither sqlalchemy nor psycopg2; keeping them in
    # <scripts>/site-packages puts the DB driver next to this file. Install:
    #   hython -m pip install --target <scripts>/site-packages \
    #       "sqlalchemy>=2.0,<2.1" "psycopg2-binary>=2.9"
    site = os.path.join(scripts_dir, "site-packages")
    if os.path.isdir(site) and site not in sys.path:
        sys.path.insert(0, site)

    from asset_manager.plugins.registry import PluginRegistry

    PluginRegistry.auto_register()

    if not hou.isUIAvailable():  # hython / batch: registry is filled, no shelf
        return

    plugin = PluginRegistry.get_current() or PluginRegistry.get("houdini")
    if plugin is None:
        print("[asset-manager] houdini plugin not registered")
        return

    plugin.register_menu()
    print("[asset-manager] shelf tool installed  ({})".format(root))


try:
    main()
except Exception:  # noqa: BLE001 — never crash Houdini startup for a pipeline tool
    traceback.print_exc()
    print("[asset-manager] startup hook failed — see traceback above")
