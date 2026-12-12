"""Mock data layer for UI development.

Provides sample project/asset data so the UI can be developed
and tested without a database connection.

All data lives in memory; no filesystem access required.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import List

from asset_manager.core.publish_stream import label as stream_label
from asset_manager.core.publish_stream import split_path, stream_rows


# ──────────────────────────────────────────────────────────────
# Data Types
# ──────────────────────────────────────────────────────────────


@dataclass
class ShotSummary:
    """Brief shot info displayed in the shot list."""

    name: str


@dataclass
class SequenceSummary:
    """Brief sequence info with its shots."""

    name: str
    shots: List[ShotSummary] = field(default_factory=list)


@dataclass
class ShowSummary:
    """Brief show info with its sequences."""

    name: str
    sequences: List[SequenceSummary] = field(default_factory=list)


@dataclass
class AssetSummary:
    """A single published asset / version."""

    name: str
    department: str  # comp, lighting, fx, model, etc.
    version: str  # v001, v002, etc.
    status: str  # published | approved | deprecated | pending
    published_date: str  # ISO date string
    publisher: str
    file_path: str
    notes: str = ""
    # Provenance, not identity: which application produced this publish.
    # Blank is legitimate (rows published before the recorder knew the DCC),
    # which is why the detail pane renders "—" instead of inventing a name.
    dcc: str = ""
    # Stream identity (2026-11-28): which stream and where in it. One row per
    # (asset, publish_type, stream_version) — see
    # asset_manager.core.publish_stream.
    publish_type: str = ""
    stream_version: int = 0
    is_latest: bool = True

    @property
    def label(self) -> str:
        """Version as shown on screen: `cache v003`, stream name included."""
        if self.stream_version:
            return stream_label(self.publish_type, self.stream_version)
        return self.version


@dataclass
class FeedbackRecord:
    """A single feedback entry on an asset."""

    date: str
    author: str
    message: str
    resolution: str  # approved | pending | rejected


@dataclass
class AssetDetail:
    """Full detail of a selected asset, including feedback and versions."""

    name: str
    department: str
    current_version: str
    status: str
    file_path: str
    published_date: str
    publisher: str
    notes: str
    dcc: str = ""  # provenance — see AssetSummary.dcc
    feedback: List[FeedbackRecord] = field(default_factory=list)
    versions: List[AssetSummary] = field(default_factory=list)


# ──────────────────────────────────────────────────────────────
# Status helpers
# ──────────────────────────────────────────────────────────────

STATUS_ORDER = {"pending": 0, "approved": 1, "published": 2, "deprecated": 3}

STATUS_LABELS = {
    "pending": "Pending",
    "approved": "Approved",
    "published": "Published",
    "deprecated": "Deprecated",
}

# Canonical department vocabulary — the display order used by every sort.
# Mirrors `pipeline_hatch/config/dcc.yaml:pipeline.departments`; the rationale
# lives in `pipeline_hatch/docs/VOCABULARY.md` (department = data axis,
# DCC = run axis). Keep this list identical to the launcher's, or the same
# shot sorts differently in two tools.
CANONICAL_DEPARTMENTS: tuple[str, ...] = (
    "model",
    "rig",
    "anim",
    "layout",
    "fx",
    "lighting",
    "comp",
)

DEPARTMENT_ORDER = {
    name: i for i, name in enumerate(CANONICAL_DEPARTMENTS)
}

# Legacy → canonical spellings. Only add names that actually occur in the
# DB: an alias is a compatibility shim, not a second vocabulary.
DEPARTMENT_ALIASES = {
    "animation": "anim",
    "light": "lighting",
}

# Aliases must not sink below unknown departments when sorted.
for _alias, _canonical in DEPARTMENT_ALIASES.items():
    if _canonical in DEPARTMENT_ORDER:
        DEPARTMENT_ORDER[_alias] = DEPARTMENT_ORDER[_canonical]


def canonical_department(value: str) -> str:
    """Normalise a department string to its canonical spelling.

    Unknown values are returned lowercased/trimmed unchanged — dropping or
    rewriting data we don't recognise would hide a real mismatch.
    """
    dept = (value or "").strip().lower()
    return DEPARTMENT_ALIASES.get(dept, dept)


# ──────────────────────────────────────────────────────────────
# Mock Data: Shows / Sequences / Shots
# ──────────────────────────────────────────────────────────────

_MOCK_SHOWS: list[ShowSummary] = [
    ShowSummary(
        name="CyberPunk",
        sequences=[
            SequenceSummary(
                name="seq001_city",
                shots=[ShotSummary(n) for n in [
                    "cy_city_0010", "cy_city_0020", "cy_city_0030",
                    "cy_city_0040", "cy_city_0050", "cy_city_0060",
                    "cy_city_0070", "cy_city_0080", "cy_city_0090",
                ]],
            ),
            SequenceSummary(
                name="seq002_interior",
                shots=[ShotSummary(n) for n in [
                    "cy_int_0010", "cy_int_0020", "cy_int_0030",
                    "cy_int_0040", "cy_int_0050", "cy_int_0060",
                ]],
            ),
            SequenceSummary(
                name="seq003_chase",
                shots=[ShotSummary(n) for n in [
                    "cy_chase_0010", "cy_chase_0020", "cy_chase_0030",
                    "cy_chase_0040", "cy_chase_0050",
                ]],
            ),
        ],
    ),
    ShowSummary(
        name="DragonLand",
        sequences=[
            SequenceSummary(
                name="seq001_forest",
                shots=[ShotSummary(n) for n in [
                    "dl_for_0010", "dl_for_0020", "dl_for_0030", "dl_for_0040",
                ]],
            ),
            SequenceSummary(
                name="seq002_castle",
                shots=[ShotSummary(n) for n in [
                    "dl_cast_0010", "dl_cast_0020", "dl_cast_0030",
                    "dl_cast_0040", "dl_cast_0050",
                ]],
            ),
        ],
    ),
    ShowSummary(
        name="SpaceOdyssey",
        sequences=[
            SequenceSummary(
                name="seq001_launch",
                shots=[ShotSummary(n) for n in [
                    "so_laun_0010", "so_laun_0020",
                ]],
            ),
            SequenceSummary(
                name="seq002_voyage",
                shots=[ShotSummary(n) for n in [
                    "so_voy_0010", "so_voy_0020", "so_voy_0030",
                    "so_voy_0040", "so_voy_0050", "so_voy_0060",
                ]],
            ),
        ],
    ),
]


# ──────────────────────────────────────────────────────────────
# Mock Data: Assets (per shot)
# ──────────────────────────────────────────────────────────────

_MOCK_ASSETS: dict[str, list[AssetSummary]] = {
    # ── CyberPunk / seq001_city ──────────────────────────────
    "cy_city_0010": [
        AssetSummary("cy_city_0010_comp", "comp", "v003", "published",
                      "2026-06-20", "frank",
                      "/publish/CyberPunk/seq001_city/cy_city_0010/comp/v003/cy_city_0010_comp_v003.nk",
                      "Final composite with color grading"),
        AssetSummary("cy_city_0010_comp", "comp", "v002", "approved",
                      "2026-06-18", "frank",
                      "/publish/.../comp/v002/cy_city_0010_comp_v002.nk",
                      "Color balance adjusted"),
        AssetSummary("cy_city_0010_comp", "comp", "v001", "deprecated",
                      "2026-06-15", "alice",
                      "/publish/.../comp/v001/cy_city_0010_comp_v001.nk",
                      "Initial comp"),
        AssetSummary("cy_city_0010_lighting", "lighting", "v002", "published",
                      "2026-06-19", "bob",
                      "/publish/.../lighting/v002/cy_city_0010_lighting_v002.usd",
                      "Final lighting pass"),
        AssetSummary("cy_city_0010_lighting", "lighting", "v001", "approved",
                      "2026-06-17", "bob",
                      "/publish/.../lighting/v001/cy_city_0010_lighting_v001.usd",
                      "Initial lighting"),
        AssetSummary("cy_city_0010_fx", "fx", "v002", "published",
                      "2026-06-21", "charlie",
                      "/publish/.../fx/v002/cy_city_0010_fx_v002.usd",
                      "Rain particle system finalized"),
        AssetSummary("cy_city_0010_fx", "fx", "v001", "deprecated",
                      "2026-06-16", "charlie",
                      "/publish/.../fx/v001/cy_city_0010_fx_v001.usd",
                      "Initial fx pass"),
    ],
    "cy_city_0020": [
        AssetSummary("cy_city_0020_comp", "comp", "v002", "published",
                      "2026-06-22", "frank",
                      "/publish/.../comp/v002/cy_city_0020_comp_v002.nk",
                      "Grade approved by supe"),
        AssetSummary("cy_city_0020_comp", "comp", "v001", "approved",
                      "2026-06-19", "alice",
                      "/publish/.../comp/v001/cy_city_0020_comp_v001.nk",
                      "First comp"),
        AssetSummary("cy_city_0020_lighting", "lighting", "v001", "published",
                      "2026-06-20", "bob",
                      "/publish/.../lighting/v001/cy_city_0020_lighting_v001.usd",
                      "Lighting final"),
    ],
    # ── CyberPunk / seq002_interior ──────────────────────────
    "cy_int_0010": [
        AssetSummary("cy_int_0010_comp", "comp", "v002", "published",
                      "2026-06-23", "frank",
                      "/publish/.../comp/v002/cy_int_0010_comp_v002.nk",
                      "Interior comp final"),
        AssetSummary("cy_int_0010_comp", "comp", "v001", "approved",
                      "2026-06-21", "frank",
                      "/publish/.../comp/v001/cy_int_0010_comp_v001.nk",
                      "WIP comp"),
        AssetSummary("cy_int_0010_lighting", "lighting", "v001", "published",
                      "2026-06-22", "bob",
                      "/publish/.../lighting/v001/cy_int_0010_lighting_v001.usd",
                      "Interior warm lighting"),
    ],
    # ── DragonLand / seq001_forest ───────────────────────────
    "dl_for_0010": [
        AssetSummary("dl_for_0010_comp", "comp", "v003", "published",
                      "2026-06-24", "david",
                      "/publish/.../comp/v003/dl_for_0010_comp_v003.nk",
                      "Forest composite with mist"),
        AssetSummary("dl_for_0010_comp", "comp", "v002", "approved",
                      "2026-06-22", "david",
                      "/publish/.../comp/v002/dl_for_0010_comp_v002.nk",
                      "Color corrected"),
        AssetSummary("dl_for_0010_comp", "comp", "v001", "deprecated",
                      "2026-06-20", "eve",
                      "/publish/.../comp/v001/dl_for_0010_comp_v001.nk",
                      "Initial composite"),
    ],
}

# Feedback records
_MOCK_FEEDBACK: dict[str, list[FeedbackRecord]] = {
    "cy_city_0010_comp_v003": [
        FeedbackRecord("2026-06-21", "Supervisor", "Color looks great, approved", "approved"),
        FeedbackRecord("2026-06-20", "Supervisor", "Please reduce saturation in highlights", "rejected"),
    ],
    "cy_city_0010_comp_v002": [
        FeedbackRecord("2026-06-18", "TD", "Color balance adjusted per specs", "approved"),
    ],
    "cy_city_0010_lighting_v002": [
        FeedbackRecord("2026-06-19", "Supervisor", "Nice work on the ambient occlusion", "approved"),
    ],
    "cy_city_0010_fx_v002": [
        FeedbackRecord("2026-06-21", "Supervisor", "Rain density is perfect now", "approved"),
        FeedbackRecord("2026-06-20", "Supervisor", "Increase particle density", "rejected"),
    ],
}


# ──────────────────────────────────────────────────────────────
# Mock Service
# ──────────────────────────────────────────────────────────────


class MockAssetService:
    """In-memory mock of the future real AssetService."""


    def list_publishes(self, shot_name: str) -> list[AssetSummary]:
        """One row per publish — the browser's single source of truth.

        Same contract as ``DatabaseAssetService.list_publishes``: mock rows are
        already per version, so this only has to name the stream they belong to
        and mark the newest version inside each stream.
        """
        records = []
        for asset in _MOCK_ASSETS.get(shot_name, []):
            digits = re.findall(r"\d+", asset.version or "")
            records.append({
                "file_path": asset.file_path,
                "version_num": int(digits[0]) if digits else 0,
                "status": asset.status,
                "created_by": asset.publisher,
                "created_at": asset.published_date,
                "note": asset.notes,
                "publish_type": asset.publish_type,
                "stream_version": asset.stream_version,
                "source": asset,
            })
        rows = []
        for row in stream_rows(records):
            source = row["source"]
            rows.append(replace(
                source,
                version=(f"v{row['stream_version']:03d}"
                         if row["stream_version"] else source.version),
                publish_type=row["publish_type"],
                stream_version=row["stream_version"],
                is_latest=row["is_latest"],
            ))
        return rows

    def __init__(self) -> None:
        self._shows = {s.name: s for s in _MOCK_SHOWS}

    # ── Shows ────────────────────────────────────────────────

    def get_show_names(self) -> list[str]:
        return sorted(self._shows.keys())

    def get_show(self, name: str) -> ShowSummary | None:
        return self._shows.get(name)

    # ── Sequences ────────────────────────────────────────────

    def get_sequence_names(self, show: str) -> list[str]:
        s = self._shows.get(show)
        if not s:
            return []
        return [seq.name for seq in s.sequences]

    def get_sequence(self, show: str, sequence: str) -> SequenceSummary | None:
        s = self._shows.get(show)
        if not s:
            return None
        for seq in s.sequences:
            if seq.name == sequence:
                return seq
        return None

    # ── Shots ────────────────────────────────────────────────

    def get_shots(self, show: str, sequence: str) -> list[ShotSummary]:
        seq = self.get_sequence(show, sequence)
        if not seq:
            return []
        return seq.shots

    def search_shots(self, show: str, sequence: str, query: str) -> list[ShotSummary]:
        """Filter shots by name substring."""
        seq = self.get_sequence(show, sequence)
        if not seq:
            return []
        if not query.strip():
            return seq.shots
        q = query.strip().lower()
        return [s for s in seq.shots if q in s.name.lower()]

    # ── Assets ───────────────────────────────────────────────

    def get_assets(self, shot_name: str) -> list[AssetSummary]:
        """Return all published assets for a given shot."""
        return _MOCK_ASSETS.get(shot_name, [])

    def search_assets(self, shot_name: str, query: str) -> list[AssetSummary]:
        """Filter assets by name or department."""
        assets = self.get_assets(shot_name)
        if not query.strip():
            return assets
        q = query.strip().lower()
        return [a for a in assets if q in a.name.lower() or q in a.department.lower()]

    def sort_assets(self, assets: list[AssetSummary], key: str,
                    reverse: bool = False) -> list[AssetSummary]:
        """Sort assets by a given field."""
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

    def update_asset_status(self, asset_name: str, version: str,
                            new_status: str, publish_type: str | None = None,
                            stream_version: int | None = None) -> None:
        """Same contract as the database service, on the in-memory rows."""
        for shot_assets in _MOCK_ASSETS.values():
            for asset in shot_assets:
                if asset.name != asset_name:
                    continue
                # Mock rows are stored undecorated (no stream columns), so the
                # identity is read from the path the same way list_publishes
                # derives it — otherwise a stream-scoped update matches nothing.
                kind, number = asset.publish_type, asset.stream_version
                if not number:
                    kind, number = split_path(asset.file_path)
                if stream_version and number != int(stream_version):
                    continue
                if publish_type and kind != publish_type:
                    continue
                if not stream_version and not publish_type and asset.version != version:
                    continue
                asset.status = new_status
                return
        raise ValueError(f"Version {version} of '{asset_name}' not found")

    def get_asset_detail(self, asset_summary: AssetSummary) -> AssetDetail:
        """Build full AssetDetail from a summary (includes feedback + version history)."""
        shot_prefix = "_".join(asset_summary.name.split("_")[:-1])  # e.g. cy_city_0010
        detail_key = f"{asset_summary.name}_{asset_summary.version}"

        # Get feedback
        feedback = _MOCK_FEEDBACK.get(detail_key, [])

        # Get all versions of this asset
        all_assets = self.get_assets_by_name_prefix(asset_summary.name)
        versions = sorted(all_assets, key=lambda a: a.version, reverse=True)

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
            feedback=feedback,
            versions=versions,
        )

    def get_assets_by_name_prefix(self, name_prefix: str) -> list[AssetSummary]:
        """Get all versions of an asset by its base name."""
        result = []
        for shot_assets in _MOCK_ASSETS.values():
            for a in shot_assets:
                if a.name == name_prefix:
                    result.append(a)
        return result
