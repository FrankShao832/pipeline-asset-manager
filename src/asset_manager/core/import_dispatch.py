"""Import dispatch — hand an asset file to whichever DCC hosts the window.

Qt-free and DCC-free on purpose. The plugin owns the DCC-specific call
(``import_asset``); this module owns the three questions that must be answered
the same way everywhere — is there a host at all, is the file still reachable,
and what do we tell the user afterwards.

Two reasons for the separate module:

* the widget must stay dumb — Qt paint/data hot paths are no place to import a
  DCC (see the SdfTreeModel segfault in the stage-weaver notes);
* this logic has to be testable without a ``QApplication``.

The format dispatch lives in the plugins themselves (Maya: ``mayaUsdPlugin`` +
``USD Import`` / ``AbcImport`` / ``file -i``; Houdini: LOPs ``sublayer`` /
``file`` SOP / ``hipFile.merge``; Nuke: script open). Nothing per-asset is
configured here: the extension decides, and the path was decided at publish
time.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from asset_manager.plugins.base import ImportMode

NO_HOST_MESSAGE = (
    "Import needs a host application — open the Asset Manager from inside "
    "Maya, Houdini or Nuke (shelf tool / 'Y Pipeline' menu)."
)


@dataclass(frozen=True)
class ImportOutcome:
    """What happened, in terms the UI can show without knowing the DCC."""

    ok: bool
    message: str
    dcc: str | None = None

    @property
    def has_host(self) -> bool:
        return self.dcc is not None


def import_into_host(
    plugin: Any | None,
    file_path: str | None,
    mode: ImportMode = ImportMode.IMPORT,
) -> ImportOutcome:
    """Ask ``plugin`` to bring ``file_path`` into its scene.

    Returns an outcome instead of raising: a failed import is a normal event
    (file moved, publish root not mounted, DCC plugin missing) and the user
    needs the reason in a dialog, not a traceback in a console they cannot see.
    """
    dcc = getattr(plugin, "name", None) if plugin is not None else None
    if plugin is None or not dcc:
        return ImportOutcome(False, NO_HOST_MESSAGE, None)

    if not file_path:
        return ImportOutcome(
            False, "This row has no file path recorded.", dcc
        )

    if not os.path.exists(file_path):
        return ImportOutcome(
            False,
            f"File is not reachable from this machine:\n{file_path}",
            dcc,
        )

    try:
        ok = plugin.import_asset(file_path, mode)
    except Exception as exc:  # noqa: BLE001 - never let a DCC kill the window
        return ImportOutcome(False, f"Import failed in {dcc}: {exc}", dcc)

    if not ok:
        return ImportOutcome(
            False,
            f"{dcc} refused the import — see its console for details.",
            dcc,
        )

    return ImportOutcome(
        True, f"Imported {os.path.basename(file_path)} into {dcc}.", dcc
    )
