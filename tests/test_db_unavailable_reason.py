"""Why the database probe failed must be recoverable, not swallowed.

Context: the Asset Manager inside Maya showed three mock shows for weeks
because ``is_db_available()`` returned False with no explanation. These pin the
two traps found on 2026-11-22 — the SQLAlchemy default-driver change and the
silent fallback.
"""

from __future__ import annotations

from asset_manager.dal import database


def test_url_pins_the_psycopg2_dialect():
    """SQLAlchemy 2.1 resolves ``postgresql://`` to psycopg **v3**. Spelling
    the dialect out keeps the driver choice independent of the installed
    version — installing 2.1 into Maya otherwise fails with
    ``ModuleNotFoundError: psycopg`` while psycopg2 sits right there."""
    assert database.DEFAULT_DATABASE_URL.startswith("postgresql+psycopg2://")


def test_unreachable_database_records_the_reason(monkeypatch):
    # Port 1 is closed, so this fails fast and without touching the real DB.
    monkeypatch.setattr(
        database,
        "DEFAULT_DATABASE_URL",
        "postgresql+psycopg2://nobody:nope@127.0.0.1:1/none",
    )
    monkeypatch.setattr(database, "LAST_UNAVAILABLE_REASON", None)

    assert database.is_db_available() is False
    assert database.LAST_UNAVAILABLE_REASON
    assert "OperationalError" in database.LAST_UNAVAILABLE_REASON


def test_missing_sqlalchemy_reason_points_at_the_fix(monkeypatch):
    monkeypatch.setattr(database, "_ensure_sqlalchemy", lambda: False)
    monkeypatch.setattr(database, "LAST_UNAVAILABLE_REASON", None)

    assert database.is_db_available() is False
    # The reason must name the fix, not just the failure.
    assert "user site-packages" in database.LAST_UNAVAILABLE_REASON


def test_available_clears_the_reason(monkeypatch):
    """A stale reason must not linger once a later probe succeeds."""
    monkeypatch.setattr(database, "LAST_UNAVAILABLE_REASON", "old failure")
    monkeypatch.setattr(database, "DEFAULT_DATABASE_URL", _WORKING_URL)

    if not database.is_db_available():
        import pytest

        pytest.skip(f"no local PostgreSQL: {database.LAST_UNAVAILABLE_REASON}")

    assert database.LAST_UNAVAILABLE_REASON is None


_WORKING_URL = database.DEFAULT_DATABASE_URL
