"""Unit tests for PluginRegistry — DCC plugin discovery and current-DCC pick.

Registry state is CLASS-level (shared across the whole process), so every
test runs under an autouse fixture that resets it. Tests use fake plugin
classes (duck-typed against DCCPluginInterface) to stay DCC-independent.
"""

import pytest

from asset_manager.plugins.registry import PluginRegistry


def _plugin_cls(name: str, available: bool = True):
    """Build a minimal duck-typed plugin class."""

    class P:
        def __init__(self):
            self.name = name

        def is_available(self):
            return available

    return P


@pytest.fixture(autouse=True)
def _clean_registry():
    PluginRegistry._plugins.clear()
    PluginRegistry._current = None
    yield
    PluginRegistry._plugins.clear()
    PluginRegistry._current = None


class TestRegister:
    def test_register_and_get(self):
        PluginRegistry.register(_plugin_cls("nuke"))
        assert PluginRegistry.get("nuke") is not None
        assert PluginRegistry.get("nuke").name == "nuke"

    def test_get_missing_returns_none(self):
        assert PluginRegistry.get("ghost") is None

    def test_list_all_in_registration_order(self):
        PluginRegistry.register(_plugin_cls("maya"))
        PluginRegistry.register(_plugin_cls("nuke"))
        PluginRegistry.register(_plugin_cls("houdini"))
        assert PluginRegistry.list_all() == ["maya", "nuke", "houdini"]

    def test_reregister_overwrites(self):
        PluginRegistry.register(_plugin_cls("nuke", available=False))
        PluginRegistry.register(_plugin_cls("nuke", available=True))
        assert PluginRegistry.list_all() == ["nuke"]
        assert PluginRegistry.list_available() == ["nuke"]


class TestCurrentDetection:
    def test_available_plugin_becomes_current(self):
        PluginRegistry.register(_plugin_cls("nuke", available=True))
        assert PluginRegistry.get_current() is not None
        assert PluginRegistry.get_current().name == "nuke"

    def test_unavailable_never_becomes_current(self):
        PluginRegistry.register(_plugin_cls("nuke", available=False))
        assert PluginRegistry.get_current() is None

    def test_last_available_wins(self):
        PluginRegistry.register(_plugin_cls("maya", available=True))
        PluginRegistry.register(_plugin_cls("nuke", available=False))
        PluginRegistry.register(_plugin_cls("houdini", available=True))
        assert PluginRegistry.get_current().name == "houdini"

    def test_list_available_filters_unavailable(self):
        PluginRegistry.register(_plugin_cls("maya", available=True))
        PluginRegistry.register(_plugin_cls("nuke", available=False))
        assert PluginRegistry.list_available() == ["maya"]
