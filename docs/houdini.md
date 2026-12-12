# Asset Manager inside Houdini

Houdini 20.5 ships **Python 3.11.7 + PySide2 5.15**, not PySide6. Two
consequences, both measured on this machine:

```
hython 20.5.613
PySide2    OK 5.15.15
PySide6    MISSING
sqlalchemy MISSING
psycopg2   MISSING
```

1. The window itself is fine: `asset_manager.ui.qt_compat` falls back to
   PySide2, so `MainWindow` builds inside Houdini (`— hosted in houdini`).
2. The database driver is missing, so `is_db_available()` returns False and the
   window opens on mock data. Since 2026-11-22 that is at least *visible* — red
   `MOCK DATA — <reason>` chip in the status bar and `— mock data` in the title.

## Install the two packages

```bash
SITE=~/Library/Preferences/houdini/20.5/scripts/site-packages
/Applications/Houdini/Houdini20.5.613/Frameworks/Houdini.framework/Versions/20.5/Resources/bin/hython \
    -m pip install --target "$SITE" "sqlalchemy>=2.0,<2.1" "psycopg2-binary>=2.9"
```

Linux / Windows: same idea, `$HOUDINI_USER_PREF_DIR/scripts/site-packages`.
Repeat per Houdini version you actually use — prefs are version-scoped.

**Pin `sqlalchemy<2.1`** (see `docs/maya.md` for the psycopg v3 story).

## Entry point lives in the menu repo, not here

Houdini's launcher is `y_pipeline/scripts/python/y_asset_manager.py`, wired into
`Y Pipeline ▸ Y Asset Manager`. It injects two paths and then opens the window
**in-process**:

* `<asset_manager>/src` — the checkout is not pip-installed into Houdini;
* `$HOUDINI_USER_PREF_DIR/scripts/site-packages` — the driver above.

`scripts/123.py` in this repo is the alternative bring-your-own-hook: drop it
in `$HOUDINI_USER_PREF_DIR/scripts/` and it registers a shelf tool.

## Why in-process matters

Import is a *host DCC* operation. A separately spawned Asset Manager process has
no `hou`, so `resolve_host_plugin()` returns None and the only possible answer
to right-click ▸ Import is:

```
Import needs a host application — open the Asset Manager from inside Maya,
Houdini or Nuke (shelf tool / 'Y Pipeline' menu).
```

Before 2026-11-22 the menu launched a detached process precisely because the
window was believed to need PySide6. It does not — that belief was the bug.
Note the fallback in `y_asset_manager.py` still spawns standalone if the
in-process path raises: it prints a traceback and says plainly that Import will
not work there.

## Refreshing after a publish

The window is a **session singleton** (`_WINDOW` in `y_asset_manager.py`): the
menu never builds a second one, it re-shows the window it already holds. Rows
are therefore frozen at open time unless something re-queries.

Two gestures, both wired up:

| gesture | what happens |
|:--|:--|
| right panel `⟳` | `project_nav.reload()` → re-emits the selected shot → `get_assets()` |
| `Y Pipeline ▸ Y Asset Manager` again | re-shows the window **and** calls `MainWindow.reload_data()` → same re-query |

Measured before the second row existed (2026-11-28, rehearsal): PostgreSQL had
`re_test_001_fx v007` (published 17:34 from the USD cache) and the reopened
window still showed `v005` — reopening looked like "the database lost my
publish". It had not; the window simply never asked again.

Also worth knowing while reading the screen: one asset **occupies one row per
department**, and every publish of it only bumps the `Ver` column — `cache` and
`script` share that counter. And `Version v003` inside the Publisher panel is
the *file* version, not the asset version: `v003` there and `v007` in the
Asset Manager are both correct.

## What an import does, per extension

| extension | result |
|:--|:--|
| `usd` `usda` `usdc` `usdz` | `sublayer` node in `/stage`, `filepath1` = the published file |
| `bgeo` `bgeo.sc` `obj` `vdb` | `geo` with a `file` / `volume` SOP in `/obj` |
| `abc` | `alembic` SOP in `/obj` |
| `hip` `hiplc` `hipnc` | `hipFile.merge()` (or `load()` in OPEN mode) |
| `fbx` | `hipFile.importFBX()` |
| `exr` `png` … | `cop2net` + `file` COP in `/img` |

Nodes are named after the file **stem** (`AM_teapot_v002`), not the file name —
dots are legal in Houdini node names but read as filenames in the network view.
