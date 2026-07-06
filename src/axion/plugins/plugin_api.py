"""Base API for AXION plugins."""

from __future__ import annotations

from typing import Any

from .plugin_context import PluginContext


class PluginAPI:
    """Base class for plugins.

    Plugins may subclass this object and override lifecycle hooks. Hooks are
    intentionally optional to keep compatibility with simple manifest modules.
    """

    def __init__(self, context: PluginContext) -> None:
        self.context = context

    def load(self) -> None:
        """Called after the plugin is discovered and instantiated."""

    def start(self) -> None:
        """Called when the plugin becomes active."""

    def stop(self) -> None:
        """Called before unloading or application shutdown."""

    def unload(self) -> None:
        """Called after stop when the plugin is removed from memory."""

    def get_commands(self) -> dict[str, Any]:
        """Return command handlers exposed by the plugin."""

        return {}
