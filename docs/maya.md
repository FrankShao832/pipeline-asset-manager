# Asset Manager inside Maya

Maya ships its own Python (2026 → 3.11). That interpreter has **neither
sqlalchemy nor psycopg2**, so `is_db_available()` returns False, the window
opens on `MockAssetService`, and it looks completely healthy — three mock shows
instead of five real ones. Measured before the fix:

```
mayapy 3.11.9
sqlalchemy: MISSING (ModuleNotFoundError)
psycopg2:   MISSING (ModuleNotFoundError)
is_db_available: False
service: MockAssetService
```

Since 2026-11-22 the fallback is no longer silent: the status bar carries a red
`MOCK DATA — <reason>` marker and the title ends with `— mock data`.

## Install the two packages

Put them in Maya's *user* scripts directory, not in the app bundle (the bundle
is replaced on upgrade, and may not be writable):

```bash
SITE=~/Library/Preferences/Autodesk/maya/2026/scripts/site-packages
/Applications/Autodesk/maya2026/Maya.app/Contents/bin/mayapy -m pip install \
    --target "$SITE" "sqlalchemy>=2.0,<2.1" "psycopg2-binary>=2.9"
```

Linux: `~/maya/<version>/scripts/site-packages`.
Windows: `%USERPROFILE%\Documents\maya\<version>\scripts\site-packages`.

**Pin `sqlalchemy<2.1`.** In 2.1 the `postgresql://` scheme resolves to
**psycopg v3**, so `create_engine()` raises `ModuleNotFoundError: psycopg` even
though psycopg2 is installed. (The URL now spells out
`postgresql+psycopg2://`, so 2.1 would also work, but parity with the project
env is cheaper to reason about.)

## Put that directory on `sys.path`

Maya adds `<prefs>/<version>/scripts`, not its `site-packages` child. Two
safety nets exist:

1. `scripts/maya/userSetup.py` (deployed into the same `scripts/` dir) calls
   `_add_dcc_site_packages()` at startup;
2. `dal/database.py::_ensure_sqlalchemy()` retries the import after appending
   the known DCC site dirs — so a launch path that skips `userSetup.py`
   (pasted snippet, another tool's menu) still works.

## Deploy the startup hook

```bash
cp <asset_manager>/scripts/maya/userSetup.py \
   ~/Library/Preferences/Autodesk/maya/2026/scripts/userSetup.py
```

Maya executes **every** `userSetup.py` found on `sys.path`
(`maya.app.startup.basic.executeUserSetup`), so this coexists with the
`y_bootstrap` one that builds the `Y Pipeline` menu. In batch (`mayapy`) the
menu half is skipped; the plugin registry is still filled.

## Verify

```bash
/Applications/Autodesk/maya2026/Maya.app/Contents/bin/mayapy -c "
import sys; sys.path.insert(0, '<repo>/src')
from asset_manager.dal.database import is_db_available, LAST_UNAVAILABLE_REASON
print(is_db_available(), LAST_UNAVAILABLE_REASON)
from asset_manager.core.services import create_asset_service
print(type(create_asset_service()).__name__)
"
```

Expected: `True None` / `DatabaseAssetService`. In the GUI, the status bar shows
no `MOCK DATA` marker and the title has no `— mock data` suffix.
