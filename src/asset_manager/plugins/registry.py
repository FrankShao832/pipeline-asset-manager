"""DCC plugin registry — auto-discovery and management."""

from __future__ import annotations

from typing import Optional, Type

from asset_manager.plugins.base import DCCPluginInterface


class PluginRegistry:
    """Central registry for DCC plugins.

    Usage:
        PluginRegistry.auto_register()
        plugin = PluginRegistry.get_current()
        if plugin:
            plugin.register_menu()
    """

    _plugins: dict[str, DCCPluginInterface] = {}
    _current: Optional[DCCPluginInterface] = None

    # ── Registration ────────────────────────────────────────

    @classmethod
    def register(cls, plugin_class: Type[DCCPluginInterface]) -> None:
        """Register a plugin class. Auto-detects if it's the current DCC."""
        instance = plugin_class()
        cls._plugins[instance.name] = instance
        if instance.is_available():
            cls._current = instance

    @classmethod
    def auto_register(cls) -> None:
        """Discover and register all built-in DCC plugins."""
        # Lazy imports so missing DCC APIs don't break the registry
        try:
            from asset_manager.plugins.nuke.plugin import NukePlugin
            cls.register(NukePlugin)
        except ImportError:
            pass

        try:
            from asset_manager.plugins.houdini.plugin import HoudiniPlugin
            cls.register(HoudiniPlugin)
        except ImportError:
            pass

        try:
            from asset_manager.plugins.maya.plugin import MayaPlugin
            cls.register(MayaPlugin)
        except ImportError:
            pass

    # ── Query ───────────────────────────────────────────────

    @classmethod
    def get(cls, name: str) -> Optional[DCCPluginInterface]:
        """Get a plugin by name."""
        return cls._plugins.get(name)

    @classmethod
    def get_current(cls) -> Optional[DCCPluginInterface]:
        """Get the plugin matching the current DCC environment."""
        return cls._current

    @classmethod
    def list_available(cls) -> list[str]:
        """Names of all available (detected) plugins."""
        return [name for name, p in cls._plugins.items() if p.is_available()]

    @classmethod
    def list_all(cls) -> list[str]:
        """Names of all registered plugins."""
        return list(cls._plugins.keys())
