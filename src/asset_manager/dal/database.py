"""Database connection management — engine, session factory, helpers."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase

# ── Default connection ────────────────────────────────────────
# Priority: env vars → hardcoded defaults
# In production, use .env or launcher-injected env vars

DB_HOST = os.getenv("AM_DB_HOST", "localhost")
DB_PORT = os.getenv("AM_DB_PORT", "5432")
DB_NAME = os.getenv("AM_DB_NAME", "asset_manager")
DB_USER = os.getenv("AM_DB_USER", "frank")
DB_PASSWORD = os.getenv("AM_DB_PASSWORD", "")

DEFAULT_DATABASE_URL = (
    f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)


# ── Base ──────────────────────────────────────────────────────

class Base(DeclarativeBase):
    """Declarative base for all ORM models."""
    pass


# ── Engine & Session ─────────────────────────────────────────

_engine = None
_SessionFactory = None


def get_engine(url: str | None = None):
    """Get or create the SQLAlchemy engine (singleton)."""
    global _engine
    if _engine is None:
        _engine = create_engine(
            url or DEFAULT_DATABASE_URL,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            echo=os.getenv("AM_DB_ECHO", "").lower() in ("1", "true", "yes"),
        )
    return _engine


def get_session_factory():
    """Get or create the session factory (singleton)."""
    global _SessionFactory
    if _SessionFactory is None:
        _SessionFactory = sessionmaker(bind=get_engine())
    return _SessionFactory


def create_session() -> Session:
    """Create a new database session."""
    return get_session_factory()()


def init_db(url: str | None = None) -> None:
    """Create all tables. Safe to call multiple times (idempotent)."""
    from asset_manager.dal.models import (  # noqa: F401 — register models
        Show, Sequence, Shot, Asset, AssetVersion, Feedback,
    )
    engine = get_engine(url)
    Base.metadata.create_all(engine)


def drop_db(url: str | None = None) -> None:
    """Drop all tables (use with extreme caution!)."""
    engine = get_engine(url)
    Base.metadata.drop_all(engine)


def is_db_available() -> bool:
    """Check if the database is reachable (uses a fresh engine to avoid caching)."""
    from sqlalchemy import create_engine as _ce
    try:
        test_engine = _ce(DEFAULT_DATABASE_URL, pool_pre_ping=True, pool_size=1)
        with test_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        test_engine.dispose()
        return True
    except Exception:
        return False


# Avoid circular imports at module level
from sqlalchemy.orm import Session  # noqa: E402
