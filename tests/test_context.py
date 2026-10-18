"""Unit tests for VFXContext / DCCType — the launcher→DCC handoff contract.

The launcher injects env vars (PROJECT_ROOT, SHOW, SEQ, SHOT, AM_DCC_TYPE);
the DCC plugin reads them back through ``VFXContext.from_env()``. A regression
here silently breaks UI auto-selection in every DCC.
"""

import pytest

from asset_manager.core.models.context import DCCType, VFXContext


ENV_VARS = ("PROJECT_ROOT", "PUBLISH_ROOT", "SHOW", "SEQ", "SHOT", "AM_DCC_TYPE")


# ---------------------------------------------------------------------------
# DCCType
# ---------------------------------------------------------------------------


class TestDCCType:
    @pytest.mark.parametrize("raw", ["houdini", "maya", "nuke", "  MAYA "])
    def test_from_env_valid(self, monkeypatch, raw):
        monkeypatch.setenv("AM_DCC_TYPE", raw)
        assert DCCType.from_env() == DCCType(raw.strip().lower())

    @pytest.mark.parametrize("raw", ["blender", "HOUDINI18", "x"])
    def test_from_env_unknown_returns_none(self, monkeypatch, raw):
        monkeypatch.setenv("AM_DCC_TYPE", raw)
        assert DCCType.from_env() is None

    def test_from_env_unset_returns_none(self, monkeypatch):
        monkeypatch.delenv("AM_DCC_TYPE", raising=False)
        assert DCCType.from_env() is None


# ---------------------------------------------------------------------------
# VFXContext.from_env
# ---------------------------------------------------------------------------


class TestFromEnv:
    def test_reads_all_launcher_vars(self, monkeypatch):
        for var in ENV_VARS:
            monkeypatch.delenv(var, raising=False)
        monkeypatch.setenv("PROJECT_ROOT", "/proj")
        monkeypatch.setenv("PUBLISH_ROOT", "/pub")
        monkeypatch.setenv("SHOW", "CyberPunk")
        monkeypatch.setenv("SEQ", "seq010_city")
        monkeypatch.setenv("SHOT", "cp_city_0010")
        monkeypatch.setenv("AM_DCC_TYPE", "houdini")

        ctx = VFXContext.from_env()
        assert ctx.project_root == "/proj"
        assert ctx.publish_root == "/pub"
        assert ctx.show == "CyberPunk"
        assert ctx.sequence == "seq010_city"
        assert ctx.shot == "cp_city_0010"
        assert ctx.dcc_type == DCCType.HOUDINI

    def test_defaults_empty_when_unset(self, monkeypatch):
        for var in ENV_VARS:
            monkeypatch.delenv(var, raising=False)
        ctx = VFXContext.from_env()
        assert ctx.show == ""
        assert ctx.sequence == ""
        assert ctx.shot == ""
        assert ctx.dcc_type is None


# ---------------------------------------------------------------------------
# Properties
# ---------------------------------------------------------------------------


class TestProperties:
    def test_is_valid_requires_show(self):
        assert not VFXContext().is_valid
        assert VFXContext(show="CyberPunk").is_valid

    def test_has_dcc_and_dcc_name(self):
        assert VFXContext().has_dcc is False
        assert VFXContext().dcc_name == "standalone"
        assert VFXContext(dcc_type=DCCType.NUKE).dcc_name == "nuke"

    def test_asset_search_path_full(self):
        ctx = VFXContext(publish_root="/pub", show="S", sequence="Q", shot="H")
        assert ctx.asset_search_path == "/pub/S/Q/H"

    def test_asset_search_path_skips_empty_parts(self):
        ctx = VFXContext(publish_root="/pub", show="S")
        assert ctx.asset_search_path == "/pub/S"

    def test_str_contains_context_parts(self):
        ctx = VFXContext(show="CyberPunk", sequence="seq010", shot="cp_0010",
                         dcc_type=DCCType.MAYA)
        text = str(ctx)
        assert "show=CyberPunk" in text
        assert "seq=seq010" in text
        assert "shot=cp_0010" in text
        assert "dcc=maya" in text
