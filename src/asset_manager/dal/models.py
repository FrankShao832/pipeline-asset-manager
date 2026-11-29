"""SQLAlchemy ORM models for Asset Manager.

All SQLAlchemy imports are lazy (deferred to first call) so that
DCCs without sqlalchemy in their bundled Python can import the
asset_manager package without triggering a ModuleNotFoundError.

Usage:
    from asset_manager.dal.models import get_models
    Show = get_models().Show
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

# ── Lazy model registry ──────────────────────────────────────
# Models are built on first access via get_models() so that
# importing this module doesn't trigger sqlalchemy imports.

_models: Any = None  # module-like object with Show, Sequence, etc.


def get_models():
    """Return the model namespace — lazily built on first call.

    Returns an object with attributes: Show, Sequence, Shot,
    Asset, AssetVersion, Feedback.

    Safe to call when sqlalchemy is not installed — raises
    ImportError only when someone actually needs the models.
    """
    global _models
    if _models is None:
        _models = _build_models()
    return _models


def _build_models():
    """Build all ORM model classes.

    This is the only place sqlalchemy is imported in this module.
    """
    from datetime import datetime, timezone

    from sqlalchemy import (
        Column, Integer, String, Text, DateTime, ForeignKey, JSON,
        UniqueConstraint, Index,
    )
    from sqlalchemy.orm import relationship

    from asset_manager.dal.database import _get_base_class

    Base = _get_base_class()

    def _utcnow() -> datetime:
        return datetime.now(timezone.utc)

    # ── Show / Sequence / Shot ──────────────────────────

    class Show(Base):
        __tablename__ = "shows"
        id = Column(Integer, primary_key=True)
        name = Column(String(100), unique=True, nullable=False, index=True)
        code = Column(String(20), nullable=False, default="")
        description = Column(Text, default="")
        status = Column(String(20), default="active")
        created_at = Column(DateTime, default=_utcnow)
        updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)
        sequences = relationship("Sequence", back_populates="show",
                                 cascade="all, delete-orphan",
                                 order_by="Sequence.name")

        def __repr__(self) -> str:
            return f"<Show {self.name}>"

    class Sequence(Base):
        __tablename__ = "sequences"
        __table_args__ = (
            UniqueConstraint("show_id", "name", name="uq_seq_show_name"),
        )
        id = Column(Integer, primary_key=True)
        show_id = Column(Integer, ForeignKey("shows.id", ondelete="CASCADE"),
                         nullable=False)
        name = Column(String(100), nullable=False)
        code = Column(String(20), nullable=False, default="")
        description = Column(Text, default="")
        created_at = Column(DateTime, default=_utcnow)
        show = relationship("Show", back_populates="sequences")
        shots = relationship("Shot", back_populates="sequence",
                             cascade="all, delete-orphan",
                             order_by="Shot.name")

        def __repr__(self) -> str:
            return f"<Sequence {self.name}>"

    class Shot(Base):
        __tablename__ = "shots"
        __table_args__ = (
            UniqueConstraint("sequence_id", "name", name="uq_shot_seq_name"),
        )
        id = Column(Integer, primary_key=True)
        sequence_id = Column(Integer, ForeignKey("sequences.id", ondelete="CASCADE"),
                             nullable=False)
        name = Column(String(100), nullable=False)
        code = Column(String(20), nullable=False, default="")
        frame_start = Column(Integer, default=1001)
        frame_end = Column(Integer, default=1100)
        description = Column(Text, default="")
        created_at = Column(DateTime, default=_utcnow)
        sequence = relationship("Sequence", back_populates="shots")
        assets = relationship("Asset", back_populates="shot",
                              cascade="all, delete-orphan",
                              order_by="Asset.name, Asset.id.desc()")

        def __repr__(self) -> str:
            return f"<Shot {self.name}>"

    # ── Asset & Version ─────────────────────────────────

    class Asset(Base):
        __tablename__ = "assets"
        __table_args__ = (
            Index("idx_assets_shot", "shot_id"),
            Index("idx_assets_department", "department"),
            Index("idx_assets_status", "status"),
        )
        id = Column(Integer, primary_key=True)
        shot_id = Column(Integer, ForeignKey("shots.id", ondelete="CASCADE"),
                         nullable=False)
        name = Column(String(255), nullable=False)
        # The department (model/rig/anim/layout/fx/lighting/comp) is the
        # *data* axis: identity, ownership, approval, version scope.
        # dcc_type is the *run* axis — provenance only (which app made it).
        # Renamed from asset_type on 2026-11-01: that column only ever held
        # department values, so the old name was a lie about the data.
        department = Column(String(50), nullable=False)
        dcc_type = Column(String(50), nullable=False, default="")
        status = Column(String(20), default="published")
        file_path = Column(Text, nullable=False, default="")
        metadata_json = Column(JSON, default=dict)
        created_by = Column(String(100), default="")
        created_at = Column(DateTime, default=_utcnow)
        updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)
        shot = relationship("Shot", back_populates="assets")
        versions = relationship("AssetVersion", back_populates="asset",
                                cascade="all, delete-orphan",
                                order_by="AssetVersion.version_num.desc()")
        feedback = relationship("Feedback", back_populates="asset",
                                cascade="all, delete-orphan",
                                order_by="Feedback.created_at.desc()")

        def __repr__(self) -> str:
            return f"<Asset {self.name}>"

    class AssetVersion(Base):
        __tablename__ = "asset_versions"
        __table_args__ = (
            UniqueConstraint("asset_id", "version_num", name="uq_asset_version"),
        )
        id = Column(Integer, primary_key=True)
        asset_id = Column(Integer, ForeignKey("assets.id", ondelete="CASCADE"),
                          nullable=False)
        version_num = Column(Integer, nullable=False)
        # Stream identity (2026-11-28): which stream this publish belongs to and
        # where in that stream it sits. `version_num` stays what it always was —
        # the asset's internal publish sequence — because two streams on one
        # asset make a single increasing number meaningless to a person.
        publish_type = Column(String(20), nullable=True)
        stream_version = Column(Integer, nullable=True)
        file_path = Column(Text, nullable=False, default="")
        publish_note = Column(Text, default="")
        status = Column(String(20), default="published")
        created_by = Column(String(100), default="")
        created_at = Column(DateTime, default=_utcnow)
        asset = relationship("Asset", back_populates="versions")

        def __repr__(self) -> str:
            return f"<AssetVersion {self.version_num} of asset {self.asset_id}>"

    # ── Feedback ────────────────────────────────────────

    class Feedback(Base):
        __tablename__ = "feedback"
        id = Column(Integer, primary_key=True)
        asset_id = Column(Integer, ForeignKey("assets.id", ondelete="CASCADE"),
                          nullable=False)
        author = Column(String(100), nullable=False)
        message = Column(Text, nullable=False, default="")
        resolution = Column(String(20), default="pending")
        created_at = Column(DateTime, default=_utcnow)
        asset = relationship("Asset", back_populates="feedback")

        def __repr__(self) -> str:
            return f"<Feedback by {self.author} on asset {self.asset_id}>"

    # ── Namespace (simple object, avoids scoping issues) ──

    class _ModelNamespace:
        pass

    ns = _ModelNamespace()
    ns.Show = Show
    ns.Sequence = Sequence
    ns.Shot = Shot
    ns.Asset = Asset
    ns.AssetVersion = AssetVersion
    ns.Feedback = Feedback

    return ns


# ── Backwards-compatible module-level accessors ──────────────
# These are here so existing code that does:
#     from asset_manager.dal.models import Show
# still works (at the cost of triggering lazy init on import).


def __getattr__(name: str):
    """Lazy module-level attribute access (Python 3.7+).

    Supports: from asset_manager.dal.models import Show
    without triggering sqlalchemy import until the name is
    actually used.
    """
    if name in ("Show", "Sequence", "Shot", "Asset", "AssetVersion", "Feedback"):
        return getattr(get_models(), name)
    raise AttributeError(f"module 'asset_manager.dal.models' has no attribute '{name}'")
