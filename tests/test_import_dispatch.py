"""Import dispatch — the three answers that must not depend on the DCC.

No Qt, no DCC: ``import_into_host`` is what the context-menu action calls, and
every branch it can take is pinned here so a broken publish root or a missing
host produces a sentence instead of a traceback.
"""

from __future__ import annotations

import pytest

from asset_manager.core.import_dispatch import (
    NO_HOST_MESSAGE,
    ImportOutcome,
    import_into_host,
)
from asset_manager.plugins.base import ImportMode


class FakePlugin:
    """Duck-typed stand-in for DCCPluginInterface (no DCC API involved)."""

    name = "maya"

    def __init__(self, result: bool = True, raise_with: Exception | None = None):
        self.result = result
        self.raise_with = raise_with
        self.calls: list[tuple[str, ImportMode]] = []

    def import_asset(self, asset_path: str, mode: ImportMode = ImportMode.IMPORT,
                     options=None) -> bool:
        self.calls.append((asset_path, mode))
        if self.raise_with is not None:
            raise self.raise_with
        return self.result


def test_no_host_is_explained_not_raised():
    outcome = import_into_host(None, "/tmp/whatever.usd")

    assert outcome == ImportOutcome(False, NO_HOST_MESSAGE, None)
    assert outcome.has_host is False


def test_blank_path_is_refused_before_reaching_the_dcc():
    plugin = FakePlugin()

    outcome = import_into_host(plugin, "")

    assert outcome.ok is False
    assert outcome.dcc == "maya"
    assert "no file path" in outcome.message
    assert plugin.calls == []


def test_missing_file_is_refused_before_reaching_the_dcc(tmp_path):
    plugin = FakePlugin()
    missing = tmp_path / "gone_v001.usd"

    outcome = import_into_host(plugin, str(missing))

    assert outcome.ok is False
    assert "not reachable" in outcome.message
    assert str(missing) in outcome.message
    assert plugin.calls == []


def test_successful_import_forwards_path_and_mode(tmp_path):
    payload = tmp_path / "re_test_001_lighting_v001.usd"
    payload.write_bytes(b"#usda 1.0\n")
    plugin = FakePlugin()

    outcome = import_into_host(plugin, str(payload))

    assert outcome.ok is True
    assert outcome.dcc == "maya"
    assert outcome.message == (
        "Imported re_test_001_lighting_v001.usd into maya."
    )
    assert plugin.calls == [(str(payload), ImportMode.IMPORT)]


def test_reference_mode_is_passed_through(tmp_path):
    payload = tmp_path / "asset_v001.usd"
    payload.write_bytes(b"#usda 1.0\n")
    plugin = FakePlugin()

    outcome = import_into_host(plugin, str(payload), ImportMode.REFERENCE)

    assert outcome.ok is True
    assert plugin.calls == [(str(payload), ImportMode.REFERENCE)]


def test_dcc_refusal_is_reported_with_the_dcc_name(tmp_path):
    payload = tmp_path / "shot_v001.abc"
    payload.write_bytes(b"x")
    plugin = FakePlugin(result=False)

    outcome = import_into_host(plugin, str(payload))

    assert outcome.ok is False
    assert outcome.dcc == "maya"
    assert "refused" in outcome.message


def test_dcc_exception_becomes_an_outcome_not_a_crash(tmp_path):
    payload = tmp_path / "shot_v001.abc"
    payload.write_bytes(b"x")
    plugin = FakePlugin(raise_with=RuntimeError("AbcImport missing"))

    outcome = import_into_host(plugin, str(payload))

    assert outcome.ok is False
    assert "AbcImport missing" in outcome.message
    assert "maya" in outcome.message


@pytest.mark.parametrize("plugin", [None, object()])
def test_hostless_inputs_never_raise(plugin):
    """``object()`` has no ``name`` attribute — must not explode."""
    outcome = import_into_host(plugin, "/tmp/whatever.usd")

    assert outcome.ok is False
    assert outcome.has_host is False
