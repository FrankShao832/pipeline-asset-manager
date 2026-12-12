"""Database connection management — engine, session factory, helpers.

All SQLAlchemy imports are lazy (deferred to first call) so that
DCCs without sqlalchemy in their bundled Python can import the
asset_manager package without triggering a ModuleNotFoundError.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

# ── Default connection ────────────────────────────────────────
# Priority: env vars → hardcoded defaults
# In production, use .env or launcher-injected env vars

DB_HOST = os.getenv("AM_DB_HOST", "localhost")
DB_PORT = os.getenv("AM_DB_PORT", "5432")
DB_NAME = os.getenv("AM_DB_NAME", "asset_manager")
DB_USER = os.getenv("AM_DB_USER", "frank")
DB_PASSWORD = os.getenv("AM_DB_PASSWORD", "")

DEFAULT_DATABASE_URL = (
    f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)


# ── Lazy helpers ──────────────────────────────────────────────

def _get_base():
    """Return DeclarativeBase — lazily imported for DCC compatibility."""
    from sqlalchemy.orm import DeclarativeBase
    return DeclarativeBase


def _get_create_engine():
    from sqlalchemy import create_engine
    return create_engine


def _get_sessionmaker():
    from sqlalchemy.orm import sessionmaker
    return sessionmaker


def _get_text():
    from sqlalchemy import text
    return text


# ── Base ──────────────────────────────────────────────────────

def _build_base():
    """Build Base class once on first use."""
    DeclarativeBase = _get_base()

    class _Base(DeclarativeBase):
        pass

    return _Base


_Base = None


def _get_base_class():
    global _Base
    if _Base is None:
        _Base = _build_base()
    return _Base


# ── Engine & Session ─────────────────────────────────────────

_engine = None
_SessionFactory = None


def get_engine(url: str | None = None):
    """Get or create the SQLAlchemy engine (singleton)."""
    global _engine
    if _engine is None:
        create_engine = _get_create_engine()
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
        sessionmaker = _get_sessionmaker()
        _SessionFactory = sessionmaker(bind=get_engine())
    return _SessionFactory


def create_session():
    """Create a new database session."""
    from sqlalchemy.orm import Session
    return get_session_factory()()


def init_db(url: str | None = None) -> None:
    """Create all tables. Safe to call multiple times (idempotent)."""
    from asset_manager.dal.models import (  # noqa: F401 — register models
        Show, Sequence, Shot, Asset, AssetVersion, Feedback,
    )
    engine = get_engine(url)
    Base = _get_base_class()
    Base.metadata.create_all(engine)


def drop_db(url: str | None = None) -> None:
    """Drop all tables (use with extreme caution!)."""
    engine = get_engine(url)
    Base = _get_base_class()
    Base.metadata.drop_all(engine)


# ── DCC-hosted interpreter support ───────────────────────────
# Maya / Nuke / Houdini bundle their own Python. Third-party packages for a
# DCC pipeline are best installed into the DCC's *user* directory, not into the
# application bundle (wiped on upgrade, may need admin rights). Those
# directories are not on ``sys.path`` automatically, so the first import probe
# tries the known locations once.

LAST_UNAVAILABLE_REASON: Optional[str] = None


def _dcc_site_packages_candidates() -> list[str]:
    """Directories where a DCC keeps packages it does not ship."""
    home = os.path.expanduser("~")
    candidates: list[str] = []

    if sys.platform == "darwin":
        maya_root = os.path.join(
            home, "Library", "Preferences", "Autodesk", "maya"
        )
    elif os.name == "nt":
        maya_root = os.path.join(home, "Documents", "maya")
    else:
        maya_root = os.path.join(home, "maya")

    if os.path.isdir(maya_root):
        for version in sorted(os.listdir(maya_root)):
            candidates.append(
                os.path.join(maya_root, version, "scripts", "site-packages")
            )
    return candidates


def _ensure_sqlalchemy() -> bool:
    """True if sqlalchemy is importable, adding DCC site dirs if it is not."""
    try:
        import sqlalchemy  # noqa: F401
        return True
    except ImportError:
        pass

    for path in _dcc_site_packages_candidates():
        if os.path.isdir(path) and path not in sys.path:
            sys.path.append(path)

    try:
        import sqlalchemy  # noqa: F401
        return True
    except ImportError:
        return False


def is_db_available() -> bool:
    """Check if the database is reachable.

    Records *why* it is not reachable in :data:`LAST_UNAVAILABLE_REASON`.
    Returning False silently was how "the Asset Manager in Maya shows mock
    data" stayed invisible: the window looks identical either way.
    """
    global LAST_UNAVAILABLE_REASON

    if not _ensure_sqlalchemy():
        LAST_UNAVAILABLE_REASON = (
            "sqlalchemy is not installed in this Python — "
            "install it into the DCC's user site-packages"
        )
        return False

    try:
        from sqlalchemy import create_engine as _ce
        from sqlalchemy import text
    except ImportError:
        LAST_UNAVAILABLE_REASON = "sqlalchemy is not importable in this Python"
        return False

    try:
        test_engine = _ce(DEFAULT_DATABASE_URL, pool_pre_ping=True, pool_size=1)
        with test_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        test_engine.dispose()
        LAST_UNAVAILABLE_REASON = None
        return True
    except Exception as exc:  # noqa: BLE001 — probe must never raise
        LAST_UNAVAILABLE_REASON = f"{type(exc).__name__}: {exc}".strip()
        return False

