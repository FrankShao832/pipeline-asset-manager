"""Maya startup hook — put the Asset Manager under the 'Y Pipeline' menu.

Why this file exists
--------------------
The Asset Manager window is opened from inside a DCC ("hosted in maya"), and
``MainWindow`` resolves its host plugin by asking the registry which DCC it is
running in. That only works if something registered the plugin at startup —
otherwise the window opens standalone: no "hosted in maya" title, and
right-click → Import refuses with "Import needs a host application".

Maya runs ``userSetup.py`` once per session, before the user touches the UI.

Deploy
------
    cp <asset_manager>/scripts/maya/userSetup.py \
       ~/Library/Preferences/Autodesk/maya/<version>/scripts/userSetup.py

(or ``~/maya/<version>/scripts/`` on Linux, ``%USERPROFILE%\\Documents\\maya\\
<version>\\scripts`` on Windows).

Dependencies
------------
Maya's bundled Python has neither sqlalchemy nor psycopg2, so the window
silently falls back to mock data. Install them next to this file:

    mayapy -m pip install --target \\
        ~/Library/Preferences/Autodesk/maya/2026/scripts/site-packages \\
        "sqlalchemy>=2.0,<2.1" "psycopg2-binary>=2.9"

``_add_dcc_site_packages()`` below puts that directory on ``sys.path``. Pin
``<2.1``: SQLAlchemy 2.1 made ``postgresql://`` mean psycopg **v3**, and a
missing psycopg also shows up as mock data. See ``docs/maya.md``.

Rules this file obeys
---------------------
* never raise — a broken pipeline tool must not stop Maya from starting;
* never open a window — startup is not the user's moment to be interrupted;
* never register twice — Maya may source this file more than once.

It also works in ``mayapy`` / batch: the menu is skipped (there is no menu
bar), but the plugin registry is still filled so headless publishes can record
their DCC.
"""

from __future__ import annotations

import os
import sys
import traceback

ENV_ROOT = "AM_PIPELINE_ROOT"

# Last-resort location. Only used when the file is *copied* out of the repo
# (into Maya's prefs) and no AM_PIPELINE_ROOT is set; when running from the
# checkout the walk-up below finds the root first.
DEFAULT_ROOT = "/Volumes/Development/tools/pipeline/asset_manager"


def _is_root(path: str) -> bool:
    return bool(path) and os.path.isfile(
        os.path.join(path, "src", "asset_manager", "__init__.py")
    )


def _this_dir() -> str | None:
    """Directory this file lives in — ``None`` when the host did not say.

    Maya runs ``userSetup.py`` through ``exec(compile(...))``, so ``__file__``
    is *not* defined there: a plain reference raises NameError and aborts the
    whole hook before a single menu is registered (measured 2026-11-29 — same
    trap as Houdini's exec'd startup scripts). When the name is missing we ask
    ``MAYA_SCRIPT_PATH`` which of its entries actually holds us.
    """
    name = globals().get("__file__")
    if name:
        return os.path.dirname(os.path.abspath(name))
    for entry in os.environ.get("MAYA_SCRIPT_PATH", "").split(os.pathsep):
        if entry and os.path.isfile(os.path.join(entry, "userSetup.py")):
            return entry
    return None


def find_root() -> str | None:
    """Locate the asset_manager checkout, most explicit source first."""
    candidates = []

    env_root = os.environ.get(ENV_ROOT, "").strip()
    if env_root:
        candidates.append(env_root)

    # <root>/scripts/maya/userSetup.py -> <root>
    here = _this_dir()
    if here:
        candidates.append(os.path.dirname(os.path.dirname(here)))

    candidates.append(DEFAULT_ROOT)

    for candidate in candidates:
        candidate = os.path.abspath(os.path.expanduser(candidate))
        if _is_root(candidate):
            return candidate
    return None


def _add_dcc_site_packages() -> None:
    """Put this scripts directory's ``site-packages`` on sys.path.

    That is where the database driver lives (sqlalchemy + psycopg2, installed
    with ``mayapy -m pip install --target …/scripts/site-packages``). Maya does
    not add that folder automatically; without it the Asset Manager opens on
    mock data and looks perfectly healthy.
    """
    here = _this_dir()
    if here is None:
        return
    site = os.path.join(here, "site-packages")
    if os.path.isdir(site) and site not in sys.path:
        sys.path.insert(0, site)


def activate(root: str) -> None:
    """Make ``asset_manager`` importable and remember the host DCC."""
    _add_dcc_site_packages()

    src = os.path.join(root, "src")
    if src not in sys.path:
        sys.path.insert(0, src)

    from asset_manager.plugins.registry import PluginRegistry

    PluginRegistry.auto_register()  # fills registry; harmless without a DCC


def install_menu() -> str:
    """Register 'Y Pipeline > Asset Manager'. Returns what happened."""
    import maya.cmds as cmds

    if cmds.about(batch=True):
        return "batch (no menu bar)"

    from asset_manager.plugins.registry import PluginRegistry

    plugin = PluginRegistry.get_current() or PluginRegistry.get("maya")
    if plugin is None:
        return "maya plugin not registered"

    # register_menu reports what it did: "no main window yet" must not be
    # printed as "menu installed".
    return plugin.register_menu() or "menu registered"


def _install_menu_safely() -> None:
    """Register the menu once Maya is idle; never raise into the UI loop."""
    try:
        print(f"[asset-manager] {install_menu()}")
    except Exception:  # noqa: BLE001
        traceback.print_exc()


def main() -> str:
    """Wire the paths now, register the menu later.

    ``userSetup.py`` runs **before the main window exists**. Building a menu
    here reaches for ``$gMainWindow`` and raises while Maya is still bringing
    itself up — measured 2026-11-29: Maya stopped at the splash screen with an
    autoLoadPlugin error on screen, i.e. the hook could keep the artist out of
    the application. So: import paths immediately (cheap, no UI), menu
    registration deferred to the first idle moment, and nothing escapes.
    """
    root = find_root()
    if root is None:
        return (
            "asset_manager checkout not found — set AM_PIPELINE_ROOT "
            "or edit DEFAULT_ROOT"
        )

    try:
        activate(root)
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        return f"import failed: {exc}"

    try:
        import maya.cmds as cmds
        if cmds.about(batch=True):
            return "batch (no menu bar)"
        # Deferred on purpose: see the docstring. y_bootstrap's own userSetup
        # creates the Y Pipeline menu, so we must not race it either.
        cmds.evalDeferred(_install_menu_safely)
        return "menu deferred"
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        return f"menu not scheduled: {exc}"


try:
    _status = main()
    print(f"[asset-manager] {_status}")
except Exception:  # noqa: BLE001 — never break Maya startup
    traceback.print_exc()
