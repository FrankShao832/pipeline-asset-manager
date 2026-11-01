"""Seed the database with sample data matching the existing mock data."""

from __future__ import annotations

from datetime import datetime, timezone

from asset_manager.dal.database import create_session, init_db
from asset_manager.dal.models import Show, Sequence, Shot, Asset, AssetVersion, Feedback


def _utcfromiso(s: str) -> datetime:
    """Parse '2026-06-20' to a UTC datetime."""
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


# ── Seed data ─────────────────────────────────────────────────

SEED_SHOWS = [
    {
        "name": "CyberPunk",
        "code": "cy",
        "sequences": [
            {
                "name": "seq001_city",
                "code": "city",
                "shots": [
                    "cy_city_0010", "cy_city_0020", "cy_city_0030",
                    "cy_city_0040", "cy_city_0050", "cy_city_0060",
                    "cy_city_0070", "cy_city_0080", "cy_city_0090",
                ],
            },
            {
                "name": "seq002_interior",
                "code": "int",
                "shots": [
                    "cy_int_0010", "cy_int_0020", "cy_int_0030",
                    "cy_int_0040", "cy_int_0050", "cy_int_0060",
                ],
            },
            {
                "name": "seq003_chase",
                "code": "chase",
                "shots": [
                    "cy_chase_0010", "cy_chase_0020", "cy_chase_0030",
                    "cy_chase_0040", "cy_chase_0050",
                ],
            },
        ],
    },
    {
        "name": "DragonLand",
        "code": "dl",
        "sequences": [
            {
                "name": "seq001_forest",
                "code": "for",
                "shots": [
                    "dl_for_0010", "dl_for_0020", "dl_for_0030", "dl_for_0040",
                ],
            },
            {
                "name": "seq002_castle",
                "code": "cast",
                "shots": [
                    "dl_cast_0010", "dl_cast_0020", "dl_cast_0030",
                    "dl_cast_0040", "dl_cast_0050",
                ],
            },
        ],
    },
    {
        "name": "SpaceOdyssey",
        "code": "so",
        "sequences": [
            {
                "name": "seq001_launch",
                "code": "laun",
                "shots": [
                    "so_laun_0010", "so_laun_0020",
                ],
            },
            {
                "name": "seq002_voyage",
                "code": "voy",
                "shots": [
                    "so_voy_0010", "so_voy_0020", "so_voy_0030",
                    "so_voy_0040", "so_voy_0050", "so_voy_0060",
                ],
            },
        ],
    },
]

SEED_ASSETS: dict[str, list[dict]] = {
    # ── CyberPunk / seq001_city ──────────────────────────────
    "cy_city_0010": [
        {"name": "cy_city_0010_comp", "department": "comp", "dcc": "nuke",
         "versions": [
             {"v": 3, "status": "published", "date": "2026-06-20", "by": "frank",
              "path": "/publish/cyberpunk/city/v003/cy_city_0010_comp_v003.nk",
              "note": "Final composite with color grade"},
             {"v": 2, "status": "approved", "date": "2026-06-18", "by": "alice",
              "path": "/publish/cyberpunk/city/v002/cy_city_0010_comp_v002.nk",
              "note": "Updated lighting pass"},
             {"v": 1, "status": "deprecated", "date": "2026-06-15", "by": "alice",
              "path": "/publish/cyberpunk/city/v001/cy_city_0010_comp_v001.nk",
              "note": "Initial comp"},
         ]},
        {"name": "cy_city_0010_lighting", "department": "lighting", "dcc": "houdini",
         "versions": [
             {"v": 2, "status": "published", "date": "2026-06-21", "by": "bob",
              "path": "/publish/cyberpunk/city/v002/cy_city_0010_lighting_v002.usd",
              "note": "Final lighting pass"},
             {"v": 1, "status": "approved", "date": "2026-06-17", "by": "bob",
              "path": "/publish/cyberpunk/city/v001/cy_city_0010_lighting_v001.usd",
              "note": "Initial lighting"},
         ]},
        {"name": "cy_city_0010_fx", "department": "fx", "dcc": "houdini",
         "versions": [
             {"v": 2, "status": "published", "date": "2026-06-21", "by": "charlie",
              "path": "/publish/cyberpunk/city/v002/cy_city_0010_fx_v002.usd",
              "note": "Rain particle system finalized"},
             {"v": 1, "status": "deprecated", "date": "2026-06-16", "by": "charlie",
              "path": "/publish/cyberpunk/city/v001/cy_city_0010_fx_v001.usd",
              "note": "Initial fx pass"},
         ]},
    ],
    "cy_city_0020": [
        {"name": "cy_city_0020_comp", "department": "comp", "dcc": "nuke",
         "versions": [
             {"v": 2, "status": "published", "date": "2026-06-22", "by": "frank",
              "path": "/publish/cyberpunk/city/v002/cy_city_0020_comp_v002.nk",
              "note": "Grade approved by supe"},
             {"v": 1, "status": "approved", "date": "2026-06-19", "by": "alice",
              "path": "/publish/cyberpunk/city/v001/cy_city_0020_comp_v001.nk",
              "note": "First comp"},
         ]},
        {"name": "cy_city_0020_lighting", "department": "lighting", "dcc": "houdini",
         "versions": [
             {"v": 1, "status": "published", "date": "2026-06-20", "by": "bob",
              "path": "/publish/cyberpunk/city/v001/cy_city_0020_lighting_v001.usd",
              "note": "Lighting final"},
         ]},
    ],
    "cy_int_0010": [
        {"name": "cy_int_0010_comp", "department": "comp", "dcc": "nuke",
         "versions": [
             {"v": 2, "status": "published", "date": "2026-06-23", "by": "frank",
              "path": "/publish/cyberpunk/int/v002/cy_int_0010_comp_v002.nk",
              "note": "Interior comp final"},
             {"v": 1, "status": "approved", "date": "2026-06-21", "by": "frank",
              "path": "/publish/cyberpunk/int/v001/cy_int_0010_comp_v001.nk",
              "note": "WIP comp"},
         ]},
        {"name": "cy_int_0010_lighting", "department": "lighting", "dcc": "houdini",
         "versions": [
             {"v": 1, "status": "published", "date": "2026-06-22", "by": "bob",
              "path": "/publish/cyberpunk/int/v001/cy_int_0010_lighting_v001.usd",
              "note": "Interior warm lighting"},
         ]},
    ],
    "dl_for_0010": [
        {"name": "dl_for_0010_comp", "department": "comp", "dcc": "nuke",
         "versions": [
             {"v": 3, "status": "published", "date": "2026-06-24", "by": "david",
              "path": "/publish/dragonland/for/v003/dl_for_0010_comp_v003.nk",
              "note": "Forest composite with mist"},
             {"v": 2, "status": "approved", "date": "2026-06-22", "by": "david",
              "path": "/publish/dragonland/for/v002/dl_for_0010_comp_v002.nk",
              "note": "Color corrected"},
             {"v": 1, "status": "approved", "date": "2026-06-20", "by": "eve",
              "path": "/publish/dragonland/for/v001/dl_for_0010_comp_v001.nk",
              "note": "First light comp"},
         ]},
    ],
}

SEED_FEEDBACK: dict[str, list[dict]] = {
    "cy_city_0010": [
        {"author": "supe", "date": "2026-06-20",
         "message": "Color balance looks good. Approved for delivery.",
         "resolution": "approved"},
        {"author": "supe", "date": "2026-06-19",
         "message": "Saturation is too high on the neon signs. Needs adjustment.",
         "resolution": "rejected"},
    ],
    "cy_city_0020": [
        {"author": "supe", "date": "2026-06-21",
         "message": "Grade approved. Good work.",
         "resolution": "approved"},
    ],
}


def seed() -> None:
    """Run the seed — creates tables and inserts sample data."""
    init_db()

    with create_session() as session:
        # ── Shows ────────────────────────────────────────────
        for sd in SEED_SHOWS:
            show = Show(name=sd["name"], code=sd["code"])
            session.add(show)
            session.flush()  # get show.id

            for seqd in sd["sequences"]:
                seq = Sequence(show_id=show.id, name=seqd["name"],
                               code=seqd["code"])
                session.add(seq)
                session.flush()

                for shot_name in seqd["shots"]:
                    shot = Shot(sequence_id=seq.id, name=shot_name,
                                code=shot_name.split("_")[-1])
                    session.add(shot)
                    session.flush()

                    # ── Assets ───────────────────────────────
                    asset_defs = SEED_ASSETS.get(shot_name, [])
                    for ad in asset_defs:
                        latest_ver = max(v["v"] for v in ad["versions"])
                        asset = Asset(
                            shot_id=shot.id,
                            name=ad["name"],
                            department=ad["department"],
                            dcc_type=ad["dcc"],
                            status=next(
                                v["status"] for v in ad["versions"]
                                if v["v"] == latest_ver
                            ),
                            file_path=next(
                                v["path"] for v in ad["versions"]
                                if v["v"] == latest_ver
                            ),
                            created_by=next(
                                v["by"] for v in ad["versions"]
                                if v["v"] == latest_ver
                            ),
                            created_at=_utcfromiso(
                                next(
                                    v["date"] for v in ad["versions"]
                                    if v["v"] == latest_ver
                                )
                            ),
                        )
                        session.add(asset)
                        session.flush()

                        for vd in ad["versions"]:
                            av = AssetVersion(
                                asset_id=asset.id,
                                version_num=vd["v"],
                                file_path=vd["path"],
                                publish_note=vd["note"],
                                status=vd["status"],
                                created_by=vd["by"],
                                created_at=_utcfromiso(vd["date"]),
                            )
                            session.add(av)

                    # ── Feedback ─────────────────────────────
                    fb_list = SEED_FEEDBACK.get(shot_name, [])
                    if fb_list:
                        # Link feedback to the first asset of the shot
                        first_asset = (
                            session.query(Asset)
                            .filter(Asset.shot_id == shot.id)
                            .first()
                        )
                        if first_asset:
                            for fb in fb_list:
                                session.add(Feedback(
                                    asset_id=first_asset.id,
                                    author=fb["author"],
                                    message=fb["message"],
                                    resolution=fb["resolution"],
                                    created_at=_utcfromiso(fb["date"]),
                                ))

        session.commit()
        print("✅ Database seeded successfully!")


if __name__ == "__main__":
    seed()
