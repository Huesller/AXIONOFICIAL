"""AXION plugin engine foundation.

This package contains the core plugin abstractions used by the AXION
application layer. The implementation is intentionally small and dependency
light so it can be safely wired into the Core Locked architecture.
"""

from .plugin_api import PluginAPI
from .plugin_context import PluginContext
from .plugin_loader import PluginLoader
from .plugin_manager import PluginManager
from .plugin_manifest import PluginManifest
from .plugin_registry import PluginRegistry, PluginState

__all__ = [
    "PluginAPI",
    "PluginContext",
    "PluginLoader",
    "PluginManager",
    "PluginManifest",
    "PluginRegistry",
    "PluginState",
]
