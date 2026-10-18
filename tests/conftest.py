"""Shared test fixtures for Asset Manager.

Strategy: swap the DAL's singleton engine for an in-memory SQLite database
and monkeypatch the service layer's ``create_session`` binding onto it.
This runs the REAL service code end-to-end with zero PostgreSQL dependency —
all column types used by the models (String/Text/DateTime/JSON/Integer) are
portable to SQLite.

The real ``get_engine(url)`` path is NOT exercised here: its hardcoded
``max_overflow`` kwarg conflicts with SQLite's SingletonThreadPool, so the
fixture builds a StaticPool engine directly (the standard single-connection
in-memory recipe).
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
for _p in (str(SRC), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import asset_manager.dal.database as dal_db  # noqa: E402


@pytest.fixture()
def db(monkeypatch):
    """Fresh in-memory SQLite DB wired into the DAL + service layer."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    dal_db._engine = engine
    dal_db._SessionFactory = sessionmaker(bind=engine)

    # Build the lazy model registry against the DAL's singleton Base,
    # then create all tables.
    from asset_manager.dal.models import Show  # noqa: F401 — triggers get_models()

    Base = dal_db._get_base_class()
    Base.metadata.create_all(engine)

    # The service imports create_session by name at module load; point
    # that binding at the test session factory.
    import asset_manager.core.services.db_asset_service as svc_mod

    monkeypatch.setattr(svc_mod, "create_session", lambda: dal_db._SessionFactory())

    yield dal_db

    engine.dispose()
    dal_db._engine = None
    dal_db._SessionFactory = None
