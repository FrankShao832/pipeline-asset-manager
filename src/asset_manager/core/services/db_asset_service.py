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
from asset_manager.core.publish_stream import label as stream_label
from asset_manager.core.publish_stream import split_path, stream_rows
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
    canonical_department,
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
                publish_type, stream_version = split_path(
                    (latest.file_path if latest else a.file_path) or ""
                )
                if not stream_version and latest:
                    stream_version = latest.version_num
                result.append(AssetSummary(
                    name=a.name,
                    department=a.department,
                    version=f"v{stream_version:03d}" if stream_version else "v001",
                    status=a.status,
                    published_date=(
                        latest.created_at.strftime("%Y-%m-%d %H:%M") if latest
                        else a.created_at.strftime("%Y-%m-%d %H:%M")
                    ),
                    publisher=latest.created_by if latest else a.created_by,
                    file_path=latest.file_path if latest else a.file_path,
                    notes=latest.publish_note if latest else "",
                    dcc=a.dcc_type or "",
                    publish_type=publish_type,
                    stream_version=stream_version,
                ))
            return result

    def list_publishes(self, shot_name: str) -> list[AssetSummary]:
        """One row per publish — the browser's single source of truth.

        A row is one *stream version* (asset × publish_type × version), not one
        asset: ``re_test_001_fx`` is both ``script v005`` and ``cache v003``, and
        the table, the "latest only" filter and the footer counts all read this
        one list so they cannot disagree.

        ``version_num`` stays the asset's internal publish sequence (it is the
        unique key); the number shown to the artist comes from the stream.
        """
        with create_session() as session:
            shot = session.query(DBShot).filter(DBShot.name == shot_name).first()
            if not shot:
                return []
            db_assets = (
                session.query(DBAsset)
                .filter(DBAsset.shot_id == shot.id)
                .options(joinedload(DBAsset.versions))
                .order_by(DBAsset.name)
                .all()
            )
            result: list[AssetSummary] = []
            for asset in db_assets:
                records = [
                    {
                        "file_path": version.file_path or "",
                        "version_num": version.version_num,
                        "status": version.status or "published",
                        "created_by": version.created_by or "",
                        "created_at": version.created_at,
                        "note": version.publish_note or "",
                        "publish_type": version.publish_type or "",
                        "stream_version": version.stream_version or 0,
                    }
                    for version in asset.versions
                ]
                for row in stream_rows(records):
                    created = row["created_at"]
                    result.append(AssetSummary(
                        name=asset.name,
                        department=asset.department,
                        version=f"v{row['stream_version']:03d}"
                        if row["stream_version"] else "v001",
                        status=row["status"],
                        published_date=(
                            created.strftime("%Y-%m-%d %H:%M") if created else ""
                        ),
                        publisher=row["created_by"],
                        file_path=row["file_path"],
                        notes=row["note"],
                        dcc=asset.dcc_type or "",
                        publish_type=row["publish_type"],
                        stream_version=row["stream_version"],
                        is_latest=row["is_latest"],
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
            "department": lambda a: (
                DEPARTMENT_ORDER.get(a.department, 99), a.name,
                a.publish_type, -a.stream_version,
            ),
            "name": lambda a: a.name,
            "version": lambda a: (a.name, a.publish_type, a.stream_version),
            "latest": lambda a: (not a.is_latest, a.name, a.publish_type),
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
                    dcc=asset_summary.dcc,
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

            records = [
                {
                    "file_path": version.file_path or "",
                    "version_num": version.version_num,
                    "status": version.status or "published",
                    "created_by": version.created_by or "",
                    "created_at": version.created_at,
                    "note": version.publish_note or "",
                    "publish_type": version.publish_type or "",
                    "stream_version": version.stream_version or 0,
                }
                for version in db_asset.versions
            ]
            rows = stream_rows(records)
            versions = [
                AssetSummary(
                    name=db_asset.name,
                    department=db_asset.department,
                    version=f"v{row['stream_version']:03d}"
                    if row["stream_version"] else "v001",
                    status=row["status"],
                    published_date=(
                        row["created_at"].strftime("%Y-%m-%d %H:%M")
                        if row["created_at"] else ""
                    ),
                    publisher=row["created_by"],
                    file_path=row["file_path"],
                    notes=row["note"],
                    dcc=db_asset.dcc_type or "",
                    publish_type=row["publish_type"],
                    stream_version=row["stream_version"],
                    is_latest=row["is_latest"],
                )
                for row in rows
            ]

            # Answer for the row that was clicked, not for the asset's newest
            # publish. The two differ as soon as an asset has two streams: the
            # browser row says `cache v003` while the newest row in the table is
            # `script v005`, and the detail pane used to fill Path/Date/Notes
            # from that newest row — so a cache row displayed a .hip path
            # (measured in Houdini, 2026-11-29).
            wanted_type = getattr(asset_summary, "publish_type", "") or ""
            wanted_version = getattr(asset_summary, "stream_version", 0) or 0
            chosen = None
            if wanted_version:
                chosen = next(
                    (r for r in rows
                     if r["publish_type"] == wanted_type
                     and r["stream_version"] == wanted_version),
                    None,
                )
            if chosen is None and asset_summary.file_path:
                chosen = next(
                    (r for r in rows if r["file_path"] == asset_summary.file_path),
                    None,
                )
            if chosen is None:
                chosen = rows[0] if rows else None

            created = chosen["created_at"] if chosen else db_asset.created_at
            return AssetDetail(
                name=db_asset.name,
                department=db_asset.department,
                current_version=(
                    stream_label(chosen["publish_type"], chosen["stream_version"])
                    if chosen and chosen["stream_version"] else asset_summary.version
                ),
                status=chosen["status"] if chosen else db_asset.status,
                file_path=(
                    chosen["file_path"] if chosen else db_asset.file_path
                ),
                published_date=(
                    created.strftime("%Y-%m-%d %H:%M") if created else ""
                ),
                publisher=(
                    chosen["created_by"] if chosen else db_asset.created_by
                ),
                notes=chosen["note"] if chosen else "",
                dcc=db_asset.dcc_type or "",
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
                        department=a.department,
                        version=f"v{v.version_num:03d}",
                        status=v.status,
                        published_date=v.created_at.strftime("%Y-%m-%d"),
                        publisher=v.created_by,
                        file_path=v.file_path,
                        notes=v.publish_note,
                        dcc=a.dcc_type or "",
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
                            new_status: str, publish_type: str | None = None,
                            stream_version: int | None = None) -> None:
        """Update the status of one published item.

        ``version`` is the label on screen (``cache v003``) or a bare ``v003``;
        ``publish_type`` / ``stream_version`` say *which stream*. Both matter:
        on an asset with two streams ``v003`` exists twice, and the old
        interpretation — "the row whose version_num is 3" — is a completely
        different row. Approving ``script v005`` therefore wrote to the cache's
        ``v001``: the table looked updated (in memory) until a reload, which
        read the untouched row back (measured 2026-11-29).
        """
        label = (version or "").strip()
        if stream_version:
            wanted_stream = int(stream_version)
        elif " " in label:
            kind, _, number = label.partition(" ")
            publish_type = publish_type or kind.strip()
            wanted_stream = int(number.strip().lstrip("vV") or 0)
        else:
            wanted_stream = int(label.lstrip("vV") or 0)

        with create_session() as session:
            db_asset = session.query(DBAsset).filter(
                DBAsset.name == asset_name
            ).first()
            if not db_asset:
                raise ValueError(f"Asset '{asset_name}' not found")

            query = session.query(DBAssetVersion).filter(
                DBAssetVersion.asset_id == db_asset.id,
                DBAssetVersion.stream_version == wanted_stream,
            )
            if publish_type:
                query = query.filter(DBAssetVersion.publish_type == publish_type)
            candidates = query.all()

            if not candidates and publish_type is None:
                # Rows written before streams were columns: the label's number
                # was the asset's publish sequence. Keep working for callers
                # that never learned about streams, but only when unambiguous.
                candidates = (
                    session.query(DBAssetVersion)
                    .filter(
                        DBAssetVersion.asset_id == db_asset.id,
                        DBAssetVersion.version_num == wanted_stream,
                    )
                    .all()
                )
            if not candidates:
                raise ValueError(
                    f"Version {version} of '{asset_name}' not found"
                    + (f" (stream {publish_type})" if publish_type else "")
                )
            if len(candidates) > 1:
                raise ValueError(
                    f"Version {version} of '{asset_name}' is ambiguous — "
                    "two streams share that number; name the stream"
                )

            db_version = candidates[0]
            db_version.status = new_status

            # Asset-level status follows only its newest row, as before — the
            # number just has to mean the same thing on both sides.
            latest = (
                session.query(DBAssetVersion)
                .filter(DBAssetVersion.asset_id == db_asset.id)
                .order_by(DBAssetVersion.version_num.desc())
                .first()
            )
            if latest and latest.id == db_version.id:
                db_asset.status = new_status

            session.commit()

    # ── Publish operations ───────────────────────────────────

    def ensure_asset(self, project: str, sequence: str, shot_name: str,
                     department: str, dcc: str = "") -> AssetSummary:
        """Find or auto-create the Show → Sequence → Shot → Asset chain.

        Args:
            project:   Show name (e.g. "CyberPunk")
            sequence:  Sequence name (e.g. "seq001_city")
            shot_name: Shot name (e.g. "cy_city_0010")
            department: Department — the data axis (e.g. "comp", "fx").
                       Legacy aliases are normalised ("animation" → "anim").
            dcc:       Application that produced the publish (provenance,
                       e.g. "nuke"). Optional but strongly preferred: a row
                       without it can no longer answer "made with what?".

        Returns:
            AssetSummary for the (existing or newly-created) Asset.
        """
        department = canonical_department(department)
        dcc = (dcc or "").strip().lower()
        with create_session() as session:
            # Show
            db_show = session.query(DBShow).filter(DBShow.name == project).first()
            if not db_show:
                db_show = DBShow(name=project, code=project[:2].lower())
                session.add(db_show)
                session.flush()

            # Sequence
            db_seq = (
                session.query(DBSequence)
                .filter(DBSequence.show_id == db_show.id,
                        DBSequence.name == sequence)
                .first()
            )
            if not db_seq:
                db_seq = DBSequence(show_id=db_show.id, name=sequence)
                session.add(db_seq)
                session.flush()

            # Shot
            db_shot = (
                session.query(DBShot)
                .filter(DBShot.sequence_id == db_seq.id,
                        DBShot.name == shot_name)
                .first()
            )
            if not db_shot:
                db_shot = DBShot(sequence_id=db_seq.id, name=shot_name)
                session.add(db_shot)
                session.flush()

            # Asset
            asset_name = f"{shot_name}_{department}"
            db_asset = (
                session.query(DBAsset)
                .filter(DBAsset.shot_id == db_shot.id,
                        DBAsset.name == asset_name)
                .first()
            )
            if not db_asset:
                db_asset = DBAsset(
                    shot_id=db_shot.id,
                    name=asset_name,
                    department=department,
                    dcc_type=dcc,
                    status="pending",
                )
                session.add(db_asset)
            elif dcc and not db_asset.dcc_type:
                # Self-healing provenance: rows created before the recorder
                # learned to pass a DCC are blank, not wrong. Fill on sight.
                db_asset.dcc_type = dcc

            session.commit()  # Commit so other sessions can see it

            # Re-read with versions for return
            db_asset = (
                session.query(DBAsset)
                .options(joinedload(DBAsset.versions))
                .filter(DBAsset.id == db_asset.id)
                .first()
            )
            latest = db_asset.versions[0] if db_asset.versions else None
            return AssetSummary(
                name=db_asset.name,
                department=db_asset.department,
                version=f"v{latest.version_num:03d}" if latest else "v001",
                status=db_asset.status,
                published_date=(
                    latest.created_at.strftime("%Y-%m-%d") if latest
                    else db_asset.created_at.strftime("%Y-%m-%d")
                ),
                publisher=latest.created_by if latest else db_asset.created_by,
                file_path=latest.file_path if latest else db_asset.file_path,
                notes=latest.publish_note if latest else "",
                dcc=db_asset.dcc_type or "",
            )

    def add_version(self, asset_name: str, file_path: str,
                    created_by: str, publish_note: str = "",
                    status: str = "pending") -> AssetSummary:
        """Create a new version on an existing asset.

        Args:
            asset_name:  Name of the existing asset
            file_path:   Published file path
            created_by:  Username
            publish_note: Optional release notes
            status:      Version status (default "pending" for review)

        Returns:
            Updated AssetSummary with the new version.
        """
        with create_session() as session:
            db_asset = (
                session.query(DBAsset)
                .options(joinedload(DBAsset.versions))
                .filter(DBAsset.name == asset_name)
                .first()
            )
            if not db_asset:
                raise ValueError(f"Asset not found: {asset_name}")

            existing = [v.version_num for v in db_asset.versions]
            next_num = max(existing) + 1 if existing else 1

            new_ver = DBAssetVersion(
            publish_type=split_path(file_path)[0] or None,
            stream_version=split_path(file_path)[1] or None,
                asset_id=db_asset.id,
                version_num=next_num,
                file_path=file_path,
                publish_note=publish_note,
                status=status,
                created_by=created_by,
            )
            session.add(new_ver)

            # Sync parent Asset to the latest version
            db_asset.file_path = file_path
            db_asset.status = status
            session.commit()

            return AssetSummary(
                name=db_asset.name,
                department=db_asset.department,
                version=f"v{next_num:03d}",
                status=status,
                published_date=new_ver.created_at.strftime("%Y-%m-%d"),
                publisher=created_by,
                file_path=file_path,
                notes=publish_note,
            )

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
