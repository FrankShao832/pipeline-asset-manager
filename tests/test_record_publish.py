"""Guard tests for scripts/record_publish.py — the external DB recorder.

The CLI is spawned from DCCs whose bundled python lacks sqlalchemy. Its
argument/context/file guards must fail fast with distinct exit codes BEFORE
any DB connection is attempted. Success-path DB writes are covered by
test_db_asset_service.py (ensure_asset + add_version).
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "record_publish.py"

CONTEXT_KEYS = ("SHOW", "SEQ", "SHOT", "DEPARTMENT", "PIPELINE_DEPARTMENT")


def _run(args, env_overrides=None) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    for key in CONTEXT_KEYS:
        env.pop(key, None)
    env.update(env_overrides or {})
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True, text=True, env=env, timeout=30,
    )


def test_no_args_prints_usage_rc2():
    r = _run([])
    assert r.returncode == 2
    assert "usage" in r.stderr.lower()


def test_missing_context_rc3(tmp_path):
    f = tmp_path / "shot_v001.abc"
    f.write_text("x")
    # SHOW/SEQ/SHOT set but no DEPARTMENT → context incomplete
    r = _run([str(f)], {"SHOW": "S", "SEQ": "Q", "SHOT": "H"})
    assert r.returncode == 3
    assert "missing context" in r.stderr


def test_department_env_fallback_accepted(tmp_path):
    """PIPELINE_DEPARTMENT is the modern name; DEPARTMENT still works as
    fallback — the guard must pass with either (fails later on file check,
    NOT with rc3)."""
    r = _run(["/nonexistent.abc"], {
        "SHOW": "S", "SEQ": "Q", "SHOT": "H", "DEPARTMENT": "comp",
    })
    assert r.returncode == 4  # past the context guard
    assert "file not found" in r.stderr


def test_file_not_found_rc4():
    r = _run(["/nonexistent.abc"], {
        "SHOW": "S", "SEQ": "Q", "SHOT": "H", "PIPELINE_DEPARTMENT": "comp",
    })
    assert r.returncode == 4
    assert "file not found" in r.stderr


# ---------------------------------------------------------------------------
# DCC provenance plumbing (assets.dcc_type)
# ---------------------------------------------------------------------------
# The CLI's context guards are covered above; these pin the *forwarding* of
# the DCC through to ensure_asset(dcc=...), using a stub service so no
# database is touched.


def _load_script():
    import importlib.util

    spec = importlib.util.spec_from_file_location("record_publish_cli", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _StubService:
    def __init__(self):
        self.calls = {}

    def ensure_asset(self, project, sequence, shot, department, dcc=""):
        import types

        self.calls["ensure_asset"] = {
            "project": project, "sequence": sequence,
            "shot": shot, "department": department, "dcc": dcc,
        }
        return types.SimpleNamespace(name=f"{shot}_{department}")

    def add_version(self, asset_name, file_path, created_by, publish_note=""):
        import types

        self.calls["add_version"] = {
            "asset_name": asset_name, "file_path": file_path,
            "created_by": created_by, "publish_note": publish_note,
        }
        return types.SimpleNamespace(version_num=1)


def _run_inprocess(tmp_path, monkeypatch, extra_env):
    script_file = tmp_path / "shot_v001.abc"
    script_file.write_text("x")

    for key in CONTEXT_KEYS + ("DCC", "PIPELINE_DCC"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("SHOW", "CyberPunk")
    monkeypatch.setenv("SEQ", "seq001_city")
    monkeypatch.setenv("SHOT", "cy_city_0010")
    monkeypatch.setenv("PIPELINE_DEPARTMENT", "comp")
    for key, value in extra_env.items():
        monkeypatch.setenv(key, value)

    mod = _load_script()
    stub = _StubService()
    monkeypatch.setattr(mod, "DatabaseAssetService", lambda: stub)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), str(script_file)])

    rc = mod.main()
    return rc, stub


def test_pipeline_dcc_forwarded_to_ensure_asset(tmp_path, monkeypatch):
    rc, stub = _run_inprocess(tmp_path, monkeypatch, {"PIPELINE_DCC": "houdini"})
    assert rc == 0
    assert stub.calls["ensure_asset"]["dcc"] == "houdini"


def test_plain_dcc_env_used_as_fallback(tmp_path, monkeypatch):
    rc, stub = _run_inprocess(tmp_path, monkeypatch, {"DCC": "nuke"})
    assert rc == 0
    assert stub.calls["ensure_asset"]["dcc"] == "nuke"


def test_missing_dcc_does_not_block_the_record(tmp_path, monkeypatch):
    """A missing DCC leaves provenance blank — it must never fail a publish."""
    rc, stub = _run_inprocess(tmp_path, monkeypatch, {})
    assert rc == 0
    assert stub.calls["ensure_asset"]["dcc"] == ""
    assert stub.calls["add_version"]["asset_name"] == "cy_city_0010_comp"
