from __future__ import annotations


class AxionError(Exception):
    """Base exception for all AXION controlled failures."""


class ConfigError(AxionError):
    """Configuration or DATA path failure."""


class AssetError(AxionError):
    """Asset Engine failure."""


class RenderError(AxionError):
    """Render Engine failure."""


class ThemeError(AxionError):
    """Theme Engine failure."""


class WorkerError(AxionError):
    """Worker Engine failure."""


class DatabaseError(AxionError):
    """Database, migration or repository failure."""


class PluginError(AxionError):
    """Plugin boundary failure."""
