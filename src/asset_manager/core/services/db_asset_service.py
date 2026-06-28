"""Database-backed AssetService — drop-in replacement for MockAssetService.

Queries PostgreSQL via SQLAlchemy and returns the same data types
(ShowSummary, AssetSummary, AssetDetail, etc.) so the UI layer
works unchanged.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import joinedload

from asset_manager.dal.database import create_session
from asset_manager.dal.models import (
    Show as DBShow,
    Sequence as DBSequence,
    Shot as DBShot,
    Asset as DBAsset,
    AssetVersion as DBAssetVersion,
    Feedback as DBFeedback,
)
from asset_manager.ui.mock_data import (
    ShowSummary,
    SequenceSummary,
    ShotSummary,
    AssetSummary,
    AssetDetail,
    FeedbackRecord,
    STATUS_ORDER,
    DEPARTMENT_ORDER,
)


class DatabaseAssetService:
    """Real asset service backed by PostgreSQL.

    Every method mirrors ``MockAssetService`` exactly — same signatures,
    same return types — so the UI widgets can swap between mock and real
    without changes.
    """

    # ── Shows ────────────────────────────────────────────────

    def get_show_names(self) -> list[str]:
        with create_session() as session:
            rows = session.query(DBShow.name).order_by(DBShow.name).all()
            return [r[0] for r in rows]

    def get_show(self, name: str) -> ShowSummary | None:
        with create_session() as session:
            db_show = (
                session.query(DBShow)
                .options(joinedload(DBShow.sequences).joinedload(DBSequence.shots))
                .filter(DBShow.name == name)
                .first()
            )
            if not db_show:
                return None
            return self._to_show_summary(db_show)

    # ── Sequences ────────────────────────────────────────────

    def get_sequence_names(self, show: str) -> list[str]:
        with create_session() as session:
            db_show = session.query(DBShow).filter(DBShow.name == show).first()
            if not db_show:
                return []
            rows = (
                session.query(DBSequence.name)
                .filter(DBSequence.show_id == db_show.id)
                .order_by(DBSequence.name)
                .all()
            )
            return [r[0] for r in rows]

    def get_sequence(self, show: str, sequence: str) -> SequenceSummary | None:
        with create_session() as session:
            db_show = session.query(DBShow).filter(DBShow.name == show).first()
            if not db_show:
                return None
            db_seq = (
                session.query(DBSequence)
                .options(joinedload(DBSequence.shots))
                .filter(
                    DBSequence.show_id == db_show.id,
                    DBSequence.name == sequence,
                )
                .first()
            )
            if not db_seq:
                return None
            return self._to_seq_summary(db_seq)

    # ── Shots ────────────────────────────────────────────────

    def get_shots(self, show: str, sequence: str) -> list[ShotSummary]:
        seq = self.get_sequence(show, sequence)
        if not seq:
            return []
        return seq.shots

    def search_shots(self, show: str, sequence: str, query: str) -> list[ShotSummary]:
        shots = self.get_shots(show, sequence)
        if not query.strip():
            return shots
        q = query.strip().lower()
        return [s for s in shots if q in s.name.lower()]

    # ── Assets ───────────────────────────────────────────────

    def get_assets(self, shot_name: str) -> list[AssetSummary]:
        with create_session() as session:
            # Find shot by name
            shot = session.query(DBShot).filter(DBShot.name == shot_name).first()
            if not shot:
                return []

            db_assets = (
                session.query(DBAsset)
                .filter(DBAsset.shot_id == shot.id)
                .options(joinedload(DBAsset.versions))
                .all()
            )

            result = []
            for a in db_assets:
                latest = a.versions[0] if a.versions else None
                result.append(AssetSummary(
                    name=a.name,
                    department=a.asset_type,
                    version=f"v{latest.version_num:03d}" if latest else "v001",
                    status=a.status,
                    published_date=(
                        latest.created_at.strftime("%Y-%m-%d") if latest
                        else a.created_at.strftime("%Y-%m-%d")
                    ),
                    publisher=latest.created_by if latest else a.created_by,
                    file_path=latest.file_path if latest else a.file_path,
                    notes=latest.publish_note if latest else "",
                ))
            return result

    def search_assets(self, shot_name: str, query: str) -> list[AssetSummary]:
        assets = self.get_assets(shot_name)
        if not query.strip():
            return assets
        q = query.strip().lower()
        return [a for a in assets if q in a.name.lower() or q in a.department.lower()]

    def sort_assets(self, assets: list[AssetSummary], key: str,
                    reverse: bool = False) -> list[AssetSummary]:
        sort_keys = {
            "department": lambda a: (DEPARTMENT_ORDER.get(a.department, 99), a.name),
            "name": lambda a: a.name,
            "version": lambda a: a.version,
            "status": lambda a: STATUS_ORDER.get(a.status, 99),
            "published_date": lambda a: a.published_date,
            "publisher": lambda a: a.publisher,
        }
        fn = sort_keys.get(key, lambda a: a.name)
        return sorted(assets, key=fn, reverse=reverse)

    def get_asset_detail(self, asset_summary: AssetSummary) -> AssetDetail:
        with create_session() as session:
            db_asset = (
                session.query(DBAsset)
                .options(
                    joinedload(DBAsset.versions),
                    joinedload(DBAsset.feedback),
                )
                .filter(DBAsset.name == asset_summary.name)
                .first()
            )
            if not db_asset:
                return AssetDetail(
                    name=asset_summary.name,
                    department=asset_summary.department,
                    current_version=asset_summary.version,
                    status=asset_summary.status,
                    file_path=asset_summary.file_path,
                    published_date=asset_summary.published_date,
                    publisher=asset_summary.publisher,
                    notes=asset_summary.notes,
                )

            feedback = [
                FeedbackRecord(
                    date=f.created_at.strftime("%Y-%m-%d"),
                    author=f.author,
                    message=f.message,
                    resolution=f.resolution,
                )
                for f in db_asset.feedback
            ]

            versions = [
                AssetSummary(
                    name=db_asset.name,
                    department=db_asset.asset_type,
                    version=f"v{v.version_num:03d}",
                    status=v.status,
                    published_date=v.created_at.strftime("%Y-%m-%d"),
                    publisher=v.created_by,
                    file_path=v.file_path,
                    notes=v.publish_note,
                )
                for v in db_asset.versions
            ]

            latest = db_asset.versions[0] if db_asset.versions else None
            return AssetDetail(
                name=db_asset.name,
                department=db_asset.asset_type,
                current_version=f"v{latest.version_num:03d}" if latest else "v001",
                status=db_asset.status,
                file_path=latest.file_path if latest else db_asset.file_path,
                published_date=(
                    latest.created_at.strftime("%Y-%m-%d") if latest
                    else db_asset.created_at.strftime("%Y-%m-%d")
                ),
                publisher=latest.created_by if latest else db_asset.created_by,
                notes=latest.publish_note if latest else "",
                feedback=feedback,
                versions=versions,
            )

    def get_assets_by_name_prefix(self, name_prefix: str) -> list[AssetSummary]:
        with create_session() as session:
            db_assets = (
                session.query(DBAsset)
                .options(joinedload(DBAsset.versions))
                .filter(DBAsset.name == name_prefix)
                .all()
            )
            result = []
            for a in db_assets:
                for v in a.versions:
                    result.append(AssetSummary(
                        name=a.name,
                        department=a.asset_type,
                        version=f"v{v.version_num:03d}",
                        status=v.status,
                        published_date=v.created_at.strftime("%Y-%m-%d"),
                        publisher=v.created_by,
                        file_path=v.file_path,
                        notes=v.publish_note,
                    ))
            return result

    # ── Write operations ─────────────────────────────────────

    def add_feedback(self, asset_name: str, author: str, message: str,
                     resolution: str = "pending") -> FeedbackRecord:
        """Add a feedback record to an asset. Returns the new record."""
        with create_session() as session:
            db_asset = (
                session.query(DBAsset)
                .filter(DBAsset.name == asset_name)
                .first()
            )
            if not db_asset:
                raise ValueError(f"Asset '{asset_name}' not found")

            fb = DBFeedback(
                asset_id=db_asset.id,
                author=author,
                message=message,
                resolution=resolution,
            )
            session.add(fb)
            session.commit()
            session.refresh(fb)

            return FeedbackRecord(
                date=fb.created_at.strftime("%Y-%m-%d"),
                author=fb.author,
                message=fb.message,
                resolution=fb.resolution,
            )

    def update_asset_status(self, asset_name: str, version: str,
                            new_status: str) -> None:
        """Update the status of a specific asset version."""
        vnum = int(version.lstrip("v").lstrip("V"))
        with create_session() as session:
            db_asset = session.query(DBAsset).filter(
                DBAsset.name == asset_name
            ).first()
            if not db_asset:
                raise ValueError(f"Asset '{asset_name}' not found")

            db_version = (
                session.query(DBAssetVersion)
                .filter(
                    DBAssetVersion.asset_id == db_asset.id,
                    DBAssetVersion.version_num == vnum,
                )
                .first()
            )
            if not db_version:
                raise ValueError(
                    f"Version {version} of '{asset_name}' not found"
                )

            db_version.status = new_status

            # Also update asset-level status if this is the latest version
            latest = (
                session.query(DBAssetVersion)
                .filter(DBAssetVersion.asset_id == db_asset.id)
                .order_by(DBAssetVersion.version_num.desc())
                .first()
            )
            if latest and latest.version_num == vnum:
                db_asset.status = new_status

            session.commit()

    # ── Internal helpers ─────────────────────────────────────

    def _to_show_summary(self, db_show: DBShow) -> ShowSummary:
        sequences = []
        for db_seq in db_show.sequences:
            shots = [ShotSummary(name=s.name) for s in db_seq.shots]
            sequences.append(SequenceSummary(name=db_seq.name, shots=shots))
        return ShowSummary(name=db_show.name, sequences=sequences)

    def _to_seq_summary(self, db_seq: DBSequence) -> SequenceSummary:
        shots = [ShotSummary(name=s.name) for s in db_seq.shots]
        return SequenceSummary(name=db_seq.name, shots=shots)
