"""Unit tests for DatabaseAssetService — the PostgreSQL-backed service.

Strategy (see conftest.py): swap the DAL singleton engine for an in-memory
SQLite DB and run the real service code end-to-end. No PostgreSQL required.

Pinned behaviors (regression anchors):
- ensure_asset must be idempotent — the publisher calls it on EVERY publish;
  duplicate chains or phantom version rows would corrupt the DB
- add_version must take max(existing)+1, NOT count+1 — with a version gap,
  count+1 collides with the uq_asset_version unique constraint
- update_asset_status must sync the asset-level status ONLY when the touched
  version is the latest
- versions come back DESC (models order_by version_num.desc()) — UI reads [0]
"""

import pytest

from asset_manager.core.services.db_asset_service import DatabaseAssetService
from asset_manager.dal.database import create_session
from asset_manager.dal.models import (
    Asset as DBAsset,
    AssetVersion as DBAssetVersion,
    Feedback as DBFeedback,
    Sequence as DBSequence,
    Shot as DBShot,
    Show as DBShow,
)
from asset_manager.ui.mock_data import (
    AssetSummary,
    STATUS_ORDER,
)

SHOW = "CyberPunk"
SEQ = "seq010_city"
SHOT = "cp_city_0010"
DEPT = "comp"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _count(model) -> int:
    with create_session() as s:
        return s.query(model).count()


def _asset_id(name: str) -> int:
    with create_session() as s:
        return s.query(DBAsset).filter(DBAsset.name == name).first().id


def _raw_version(asset_id: int, num: int) -> None:
    """Insert a version row directly (bypassing service versioning logic)."""
    with create_session() as s:
        s.add(DBAssetVersion(
            asset_id=asset_id,
            version_num=num,
            file_path=f"/fake/v{num:03d}.abc",
            created_by="seed",
        ))
        s.commit()


def _asset_row(name: str) -> DBAsset:
    """Re-read the asset row with versions eagerly loaded, so the returned
    object stays usable after its session closes."""
    from sqlalchemy.orm import joinedload

    with create_session() as s:
        return (
            s.query(DBAsset)
            .options(joinedload(DBAsset.versions))
            .filter(DBAsset.name == name)
            .first()
        )


# ---------------------------------------------------------------------------
# ensure_asset — the auto-create chain (Show → Sequence → Shot → Asset)
# ---------------------------------------------------------------------------


class TestEnsureAsset:
    def test_creates_full_chain(self, db):
        svc = DatabaseAssetService()
        summary = svc.ensure_asset(SHOW, SEQ, SHOT, DEPT)

        assert summary.name == f"{SHOT}_{DEPT}"
        assert summary.department == DEPT
        assert summary.version == "v001"
        assert summary.status == "pending"

        assert _count(DBShow) == 1
        assert _count(DBSequence) == 1
        assert _count(DBShot) == 1
        assert _count(DBAsset) == 1

    def test_idempotent_on_republish(self, db):
        """Regression: publisher calls this on every publish — must not
        duplicate the chain or create phantom version rows."""
        svc = DatabaseAssetService()
        first = svc.ensure_asset(SHOW, SEQ, SHOT, DEPT)
        second = svc.ensure_asset(SHOW, SEQ, SHOT, DEPT)

        assert _count(DBShow) == 1
        assert _count(DBAsset) == 1
        assert second.version == "v001"
        assert first.name == second.name

    def test_departments_get_separate_assets_same_shot(self, db):
        svc = DatabaseAssetService()
        a = svc.ensure_asset(SHOW, SEQ, SHOT, "comp")
        b = svc.ensure_asset(SHOW, SEQ, SHOT, "fx")
        assert a.name != b.name
        assert _count(DBAsset) == 2
        assert _count(DBShot) == 1  # shot reused, not duplicated

    def test_show_code_is_lowercased_prefix(self, db):
        DatabaseAssetService().ensure_asset(SHOW, SEQ, SHOT, DEPT)
        with create_session() as s:
            assert s.query(DBShow).first().code == "cy"

    def test_new_show_from_publish_is_queryable(self, db):
        """UI regression context: publish creating a brand-new show must be
        immediately visible via the read paths."""
        DatabaseAssetService().ensure_asset("BrandNew", "seq001", "bn_0010", DEPT)
        assert "BrandNew" in DatabaseAssetService().get_show_names()


# ---------------------------------------------------------------------------
# add_version — version increment + asset sync
# ---------------------------------------------------------------------------


class TestAddVersion:
    def test_first_version_is_v001(self, db):
        svc = DatabaseAssetService()
        a = svc.ensure_asset(SHOW, SEQ, SHOT, DEPT)
        v = svc.add_version(a.name, "/pub/v001.abc", created_by="frank",
                            publish_note="first")
        assert v.version == "v001"
        assert v.publisher == "frank"
        assert v.notes == "first"
        assert v.file_path == "/pub/v001.abc"

    def test_versions_increment(self, db):
        svc = DatabaseAssetService()
        a = svc.ensure_asset(SHOW, SEQ, SHOT, DEPT)
        svc.add_version(a.name, "/pub/v001.abc", "frank")
        v2 = svc.add_version(a.name, "/pub/v002.abc", "frank")
        assert v2.version == "v002"

    def test_next_version_takes_max_not_count(self, db):
        """Regression: with a version gap (1 and 3 exist, no 2), count+1
        would yield 3 → collides with the existing v003 under
        uq_asset_version. max+1 must yield v004."""
        svc = DatabaseAssetService()
        a = svc.ensure_asset(SHOW, SEQ, SHOT, DEPT)
        aid = _asset_id(a.name)
        _raw_version(aid, 1)
        _raw_version(aid, 3)

        v = svc.add_version(a.name, "/pub/v004.abc", "frank")
        assert v.version == "v004"
        assert _count(DBAssetVersion) == 3

    def test_asset_row_syncs_to_newest(self, db):
        svc = DatabaseAssetService()
        a = svc.ensure_asset(SHOW, SEQ, SHOT, DEPT)
        svc.add_version(a.name, "/pub/v001.abc", "frank")
        svc.add_version(a.name, "/pub/v002.abc", "frank", status="approved")
        row = _asset_row(a.name)
        assert row.file_path == "/pub/v002.abc"
        assert row.status == "approved"

    def test_missing_asset_raises(self, db):
        with pytest.raises(ValueError):
            DatabaseAssetService().add_version("ghost_comp", "/x", "frank")


# ---------------------------------------------------------------------------
# update_asset_status — conditional asset-level sync
# ---------------------------------------------------------------------------


class TestUpdateAssetStatus:
    @staticmethod
    def _seed_two_versions(db):
        svc = DatabaseAssetService()
        a = svc.ensure_asset(SHOW, SEQ, SHOT, DEPT)
        svc.add_version(a.name, "/pub/v001.abc", "frank")
        svc.add_version(a.name, "/pub/v002.abc", "frank")
        return svc, a

    def test_latest_version_updates_asset_status(self, db):
        svc, a = self._seed_two_versions(db)
        svc.update_asset_status(a.name, "v002", "approved")
        row = _asset_row(a.name)
        assert row.status == "approved"
        v2 = next(v for v in row.versions if v.version_num == 2)
        assert v2.status == "approved"

    def test_older_version_keeps_asset_status(self, db):
        """Pinning: only the LATEST version's status syncs to the asset."""
        svc, a = self._seed_two_versions(db)
        svc.update_asset_status(a.name, "v001", "deprecated")
        row = _asset_row(a.name)
        assert row.status == "pending"  # asset untouched (v001 is not latest)
        v1 = next(v for v in row.versions if v.version_num == 1)
        assert v1.status == "deprecated"

    def test_missing_asset_raises(self, db):
        with pytest.raises(ValueError):
            DatabaseAssetService().update_asset_status("ghost", "v001", "approved")

    def test_missing_version_raises(self, db):
        svc, a = self._seed_two_versions(db)
        with pytest.raises(ValueError):
            svc.update_asset_status(a.name, "v009", "approved")


# ---------------------------------------------------------------------------
# add_feedback
# ---------------------------------------------------------------------------


class TestAddFeedback:
    def test_roundtrip(self, db):
        svc = DatabaseAssetService()
        a = svc.ensure_asset(SHOW, SEQ, SHOT, DEPT)
        fb = svc.add_feedback(a.name, "molei", "looks flat", resolution="fixed")
        assert fb.author == "molei"
        assert fb.message == "looks flat"
        assert fb.resolution == "fixed"
        assert _count(DBFeedback) == 1

    def test_default_resolution_is_pending(self, db):
        svc = DatabaseAssetService()
        a = svc.ensure_asset(SHOW, SEQ, SHOT, DEPT)
        fb = svc.add_feedback(a.name, "molei", "nudge")
        assert fb.resolution == "pending"

    def test_missing_asset_raises(self, db):
        with pytest.raises(ValueError):
            DatabaseAssetService().add_feedback("ghost", "molei", "hi")


# ---------------------------------------------------------------------------
# Read paths — hierarchy, search, sort, detail
# ---------------------------------------------------------------------------


class TestHierarchyReads:
    @staticmethod
    def _seed_tree(db):
        svc = DatabaseAssetService()
        svc.ensure_asset(SHOW, "seq010_city", "cp_city_0010", DEPT)
        svc.ensure_asset(SHOW, "seq010_city", "cp_city_0020", "fx")
        svc.ensure_asset(SHOW, "seq020_lab", "cp_lab_0010", DEPT)
        svc.ensure_asset("DragonLand", "seq010_forest", "dl_forest_0010", "lighting")
        return svc

    def test_get_show_names_sorted(self, db):
        self._seed_tree(db)
        assert DatabaseAssetService().get_show_names() == ["CyberPunk", "DragonLand"]

    def test_get_show_nested_tree(self, db):
        self._seed_tree(db)
        show = DatabaseAssetService().get_show(SHOW)
        assert [s.name for s in show.sequences] == ["seq010_city", "seq020_lab"]
        city = show.sequences[0]
        assert [sh.name for sh in city.shots] == ["cp_city_0010", "cp_city_0020"]

    def test_get_show_missing_returns_none(self, db):
        assert DatabaseAssetService().get_show("Ghost") is None

    def test_get_sequence_names_scoped_per_show(self, db):
        svc = self._seed_tree(db)
        assert svc.get_sequence_names(SHOW) == ["seq010_city", "seq020_lab"]
        assert svc.get_sequence_names("DragonLand") == ["seq010_forest"]

    def test_get_sequence_names_missing_show_returns_empty(self, db):
        assert DatabaseAssetService().get_sequence_names("Ghost") == []

    def test_get_shots_filters_by_sequence(self, db):
        svc = self._seed_tree(db)
        shots = svc.get_shots(SHOW, "seq010_city")
        assert [s.name for s in shots] == ["cp_city_0010", "cp_city_0020"]

    def test_get_shots_missing_sequence_returns_empty(self, db):
        svc = self._seed_tree(db)
        assert svc.get_shots(SHOW, "seq099_ghost") == []

    def test_search_shots_case_insensitive_substring(self, db):
        svc = self._seed_tree(db)
        assert len(svc.search_shots(SHOW, "seq010_city", "CITY")) == 2
        assert [s.name for s in svc.search_shots(SHOW, "seq010_city", "0020")] == ["cp_city_0020"]
        assert len(svc.search_shots(SHOW, "seq010_city", "")) == 2  # empty → all


class TestAssetReads:
    def _seed_asset_with_versions(self, db):
        svc = DatabaseAssetService()
        a = svc.ensure_asset(SHOW, SEQ, SHOT, DEPT)
        svc.add_version(a.name, "/pub/v001.abc", "frank", publish_note="first")
        svc.add_version(a.name, "/pub/v002.abc", "molei", publish_note="second")
        return svc, a

    def test_get_assets_reports_latest_version(self, db):
        svc, a = self._seed_asset_with_versions(db)
        assets = svc.get_assets(SHOT)
        assert len(assets) == 1
        assert assets[0].version == "v002"
        assert assets[0].publisher == "molei"
        assert assets[0].file_path == "/pub/v002.abc"

    def test_get_assets_missing_shot_returns_empty(self, db):
        assert DatabaseAssetService().get_assets("ghost_0000") == []

    def test_search_assets_matches_name_or_department(self, db):
        svc = DatabaseAssetService()
        svc.ensure_asset(SHOW, SEQ, SHOT, "comp")
        svc.ensure_asset(SHOW, SEQ, SHOT, "fx")
        assert len(svc.search_assets(SHOT, "comp")) == 1       # by department
        assert len(svc.search_assets(SHOT, "0010_comp")) == 1  # by name
        assert len(svc.search_assets(SHOT, "0010")) == 2       # both names contain it
        assert len(svc.search_assets(SHOT, "")) == 2           # empty → all

    def test_get_assets_by_name_prefix_lists_every_version(self, db):
        """Pinning current behavior: despite the name, it's an EXACT name
        match returning one row per version (feed for version dropdowns)."""
        svc, a = self._seed_asset_with_versions(db)
        rows = svc.get_assets_by_name_prefix(a.name)
        assert sorted(r.version for r in rows) == ["v001", "v002"]

    def test_get_asset_detail_includes_versions_desc_and_feedback(self, db):
        svc, a = self._seed_asset_with_versions(db)
        svc.add_feedback(a.name, "molei", "looks flat")
        svc.add_feedback(a.name, "frank", "fixed in v002", resolution="fixed")

        latest = svc.get_assets(SHOT)[0]
        detail = svc.get_asset_detail(latest)

        # The version is now named by its stream (`cache v002`), the number
        # alone is no longer the unit shown to the artist.
        assert detail.current_version.endswith("v002")
        # Models order versions DESC — UI reads index 0 as latest.
        assert [v.version for v in detail.versions] == ["v002", "v001"]
        # Feedback is newest-first too.
        assert detail.feedback[0].message == "fixed in v002"
        assert len(detail.feedback) == 2

    def test_get_asset_detail_missing_builds_fallback(self, db):
        ghost = AssetSummary(
            name="ghost_comp", department="comp", version="v001",
            status="pending", published_date="", publisher="",
            file_path="", notes="",
        )
        detail = DatabaseAssetService().get_asset_detail(ghost)
        assert detail.name == "ghost_comp"
        assert detail.current_version == "v001"


class TestSortAssets:
    @staticmethod
    def _asset(name, dept, status="published"):
        return AssetSummary(
            name=name, department=dept, version="v001", status=status,
            published_date="2026-01-01", publisher="x", file_path="", notes="",
        )

    def test_by_department_uses_display_order(self, db):
        """Order follows the canonical vocabulary shared with the launcher
        (model/rig/anim/layout/fx/lighting/comp), not the old alphabetical
        guess. A mismatch here means two tools sort the same shot differently."""
        assets = [self._asset("b", "fx"), self._asset("a", "comp"),
                  self._asset("c", "lighting")]
        out = DatabaseAssetService().sort_assets(assets, "department")
        assert [a.department for a in out] == ["fx", "lighting", "comp"]

    def test_legacy_department_alias_keeps_canonical_position(self, db):
        """`animation` is a legacy spelling of `anim`; it must land at anim's
        slot, not at the bottom with the unknowns."""
        assets = [self._asset("a", "comp"), self._asset("b", "animation"),
                  self._asset("c", "model")]
        out = DatabaseAssetService().sort_assets(assets, "department")
        assert [a.department for a in out] == ["model", "animation", "comp"]

    def test_unknown_department_sorts_last(self, db):
        assets = [self._asset("a", "zzz_unknown"), self._asset("b", "model")]
        out = DatabaseAssetService().sort_assets(assets, "department")
        assert [a.department for a in out] == ["model", "zzz_unknown"]

    def test_by_status_uses_status_order(self, db):
        assets = [self._asset("a", "comp", "published"),
                  self._asset("b", "comp", "pending"),
                  self._asset("c", "comp", "approved")]
        out = DatabaseAssetService().sort_assets(assets, "status")
        assert [a.status for a in out] == ["pending", "approved", "published"]

    def test_unknown_key_falls_back_to_name(self, db):
        assets = [self._asset("b", "comp"), self._asset("a", "comp")]
        out = DatabaseAssetService().sort_assets(assets, "nonexistent")
        assert [a.name for a in out] == ["a", "b"]

    def test_reverse(self, db):
        assets = [self._asset("a", "comp"), self._asset("b", "comp")]
        out = DatabaseAssetService().sort_assets(assets, "name", reverse=True)
        assert [a.name for a in out] == ["b", "a"]

    def test_status_order_constant_shape(self, db):
        """Guard the order dict the sort keys depend on."""
        assert STATUS_ORDER == {
            "pending": 0, "approved": 1, "published": 2, "deprecated": 3,
        }


# ---------------------------------------------------------------------------
# Provenance (assets.dcc_type) + department normalisation
# ---------------------------------------------------------------------------


class TestDepartmentAndDccProvenance:
    """`department` is the data axis; `dcc_type` is provenance.

    Before 2026-11-01 the column was called `asset_type` and real publishes
    left `dcc_type` blank, so a row could not answer "made with what?".
    """

    def test_department_column_holds_the_department(self, db):
        DatabaseAssetService().ensure_asset(SHOW, SEQ, SHOT, "lighting")
        row = _asset_row(f"{SHOT}_lighting")
        assert row.department == "lighting"

    def test_model_is_fully_renamed(self, db):
        """The rename must be complete — a leftover `asset_type` attribute
        would be a second truth source waiting to drift."""
        columns = {c.name for c in DBAsset.__table__.columns}
        assert "department" in columns
        assert "asset_type" not in columns

    def test_ensure_asset_records_dcc(self, db):
        DatabaseAssetService().ensure_asset(SHOW, SEQ, SHOT, "fx", dcc="houdini")
        assert _asset_row(f"{SHOT}_fx").dcc_type == "houdini"

    def test_dcc_is_normalised(self, db):
        DatabaseAssetService().ensure_asset(SHOW, SEQ, SHOT, "fx", dcc=" Houdini ")
        assert _asset_row(f"{SHOT}_fx").dcc_type == "houdini"

    def test_ensure_asset_backfills_blank_dcc(self, db):
        """Rows recorded before the recorder knew its DCC are blank, not
        wrong — the next publish fills them in."""
        DatabaseAssetService().ensure_asset(SHOW, SEQ, SHOT, "fx")
        assert _asset_row(f"{SHOT}_fx").dcc_type == ""

        DatabaseAssetService().ensure_asset(SHOW, SEQ, SHOT, "fx", dcc="houdini")
        assert _asset_row(f"{SHOT}_fx").dcc_type == "houdini"

    def test_existing_dcc_is_not_overwritten(self, db):
        """Provenance records what made the first publish; a later publish
        from another app must not rewrite history."""
        svc = DatabaseAssetService()
        svc.ensure_asset(SHOW, SEQ, SHOT, "fx", dcc="houdini")
        svc.ensure_asset(SHOW, SEQ, SHOT, "fx", dcc="maya")
        assert _asset_row(f"{SHOT}_fx").dcc_type == "houdini"

    def test_legacy_department_alias_is_normalised_on_write(self, db):
        summary = DatabaseAssetService().ensure_asset(SHOW, SEQ, SHOT, "Animation")
        assert summary.department == "anim"
        assert _asset_row(f"{SHOT}_anim").department == "anim"

    def test_department_reaches_the_summary(self, db):
        """Read path must project the column, not the old one."""
        svc = DatabaseAssetService()
        svc.ensure_asset(SHOW, SEQ, SHOT, "comp", dcc="nuke")
        summaries = svc.get_assets(SHOT)
        assert [s.department for s in summaries] == ["comp"]

    # ── Provenance must be visible, not just stored ──────────
    #
    # Recording `dcc_type` in the DB and never showing it is how a column of
    # empty strings survived three weeks unnoticed. These pin the read paths
    # the detail pane actually uses.

    def test_dcc_reaches_the_summary(self, db):
        svc = DatabaseAssetService()
        svc.ensure_asset(SHOW, SEQ, SHOT, "comp", dcc="nuke")
        assert svc.get_assets(SHOT)[0].dcc == "nuke"

    def test_dcc_reaches_the_detail(self, db):
        svc = DatabaseAssetService()
        svc.ensure_asset(SHOW, SEQ, SHOT, "comp", dcc="nuke")
        svc.add_version(f"{SHOT}_comp", "/pub/v001.exr", "frank")

        detail = svc.get_asset_detail(svc.get_assets(SHOT)[0])

        assert detail.dcc == "nuke"

    def test_blank_dcc_is_an_empty_string_not_none(self, db):
        """The detail pane renders `dcc or "—"`; None would work there, but
        "" is what the column means and what tests elsewhere compare to."""
        svc = DatabaseAssetService()
        svc.ensure_asset(SHOW, SEQ, SHOT, "fx")

        assert svc.get_assets(SHOT)[0].dcc == ""
        assert svc.get_asset_detail(svc.get_assets(SHOT)[0]).dcc == ""

    def test_detail_fallback_keeps_the_summary_dcc(self, db):
        """Detail for a row that is not in the DB falls back to the summary —
        including its provenance, so the panel never shows a dash for a row
        whose DCC is known."""
        ghost = AssetSummary(
            name="ghost_comp", department="comp", version="v001",
            status="pending", published_date="", publisher="",
            file_path="", notes="", dcc="maya",
        )
        assert DatabaseAssetService().get_asset_detail(ghost).dcc == "maya"
