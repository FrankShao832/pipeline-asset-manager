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
