"""SQLAlchemy ORM models for Asset Manager.

Mirrors the database schema defined in plan/asset_manager_rebuild.md.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Column, Integer, String, Text, DateTime, ForeignKey, JSON,
    UniqueConstraint, Index,
)
from sqlalchemy.orm import relationship

from asset_manager.dal.database import Base


# ── Helpers ───────────────────────────────────────────────────

def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ── Show / Sequence / Shot ────────────────────────────────────


class Show(Base):
    """A production/show — top-level project container."""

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
    """A sequence within a show."""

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
    """A shot within a sequence."""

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


# ── Asset & Version ───────────────────────────────────────────


class Asset(Base):
    """A published asset tied to a shot."""

    __tablename__ = "assets"
    __table_args__ = (
        Index("idx_assets_shot", "shot_id"),
        Index("idx_assets_type", "asset_type"),
        Index("idx_assets_status", "status"),
    )

    id = Column(Integer, primary_key=True)
    shot_id = Column(Integer, ForeignKey("shots.id", ondelete="CASCADE"),
                     nullable=False)
    name = Column(String(255), nullable=False)
    asset_type = Column(String(50), nullable=False)   # comp, lighting, fx, etc.
    dcc_type = Column(String(50), nullable=False, default="")
    status = Column(String(20), default="published")  # published | approved | pending | deprecated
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
    """Version history for an asset."""

    __tablename__ = "asset_versions"
    __table_args__ = (
        UniqueConstraint("asset_id", "version_num", name="uq_asset_version"),
    )

    id = Column(Integer, primary_key=True)
    asset_id = Column(Integer, ForeignKey("assets.id", ondelete="CASCADE"),
                      nullable=False)
    version_num = Column(Integer, nullable=False)
    file_path = Column(Text, nullable=False, default="")
    publish_note = Column(Text, default="")
    status = Column(String(20), default="published")
    created_by = Column(String(100), default="")
    created_at = Column(DateTime, default=_utcnow)

    asset = relationship("Asset", back_populates="versions")

    def __repr__(self) -> str:
        return f"<AssetVersion {self.version_num} of asset {self.asset_id}>"


# ── Feedback ──────────────────────────────────────────────────


class Feedback(Base):
    """Feedback record on an asset."""

    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True)
    asset_id = Column(Integer, ForeignKey("assets.id", ondelete="CASCADE"),
                      nullable=False)
    author = Column(String(100), nullable=False)
    message = Column(Text, nullable=False, default="")
    resolution = Column(String(20), default="pending")  # approved | pending | rejected
    created_at = Column(DateTime, default=_utcnow)

    asset = relationship("Asset", back_populates="feedback")

    def __repr__(self) -> str:
        return f"<Feedback by {self.author} on asset {self.asset_id}>"
