# 123.py — Houdini startup script for Asset Manager.
#
# Houdini executes this script on application startup (not per-scene).
# Use 456.py for per-scene initialization if needed.
#
# Deployment:
#   Place this file in any directory on $HOUDINI_PATH/scripts/
#   e.g. ~/houdini20.5/scripts/123.py
#   Or set HOUDINI_PATH to include this directory.

import os
import sys
import traceback

# ── Discover asset_manager package root ─────────────────────
# Walk up from this script's location to find the project root
# (the directory containing src/asset_manager/__init__.py).
# This works regardless of where 123.py is placed, as long as
# it lives inside the asset_manager project tree.

_script_dir = os.path.dirname(os.path.abspath(__file__))

# Search upward for the asset_manager project root
_search = _script_dir
for _depth in range(5):
    _init_py = os.path.join(_search, "src", "asset_manager", "__init__.py")
    if os.path.isfile(_init_py):
        _project_root = _search
        break
    _parent = os.path.dirname(_search)
    if _parent == _search:
        _project_root = None
        break
    _search = _parent
else:
    _project_root = None

if _project_root is None:
    # Fallback: assume this script is at <project>/scripts/123.py
    _project_root = os.path.dirname(_script_dir)

_src_dir = os.path.join(_project_root, "src")
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

# ── Register and launch ─────────────────────────────────────

try:
    from asset_manager.plugins.registry import PluginRegistry

    PluginRegistry.auto_register()
    plugin = PluginRegistry.get_current()

    if plugin is not None:
        plugin.register_menu()
    else:
        # Even without auto-detection, register the shelf tool
        from asset_manager.plugins.houdini.plugin import HoudiniPlugin
        plugin = HoudiniPlugin()
        plugin.register_menu()

except Exception:
    # Never crash Houdini startup for a pipeline tool
    traceback.print_exc()
