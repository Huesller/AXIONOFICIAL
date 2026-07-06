"""In-memory plugin registry."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from .plugin_manifest import PluginManifest


class PluginState(str, Enum):
    DISCOVERED = "discovered"
    LOADED = "loaded"
    STARTED = "started"
    STOPPED = "stopped"
    FAILED = "failed"


@dataclass(slots=True)
class PluginRecord:
    manifest: PluginManifest
    plugin_dir: Path
    instance: Any | None = None
    state: PluginState = PluginState.DISCOVERED
    error: str | None = None


class PluginRegistry:
    """Stores discovered plugins and their lifecycle state."""

    def __init__(self) -> None:
        self._records: dict[str, PluginRecord] = {}

    def register(self, manifest: PluginManifest, plugin_dir: str | Path) -> PluginRecord:
        record = PluginRecord(manifest=manifest, plugin_dir=Path(plugin_dir))
        self._records[manifest.plugin_id] = record
        return record

    def unregister(self, plugin_id: str) -> None:
        self._records.pop(plugin_id, None)

    def get(self, plugin_id: str) -> PluginRecord | None:
        return self._records.get(plugin_id)

    def require(self, plugin_id: str) -> PluginRecord:
        record = self.get(plugin_id)
        if record is None:
            raise KeyError(f"Plugin not registered: {plugin_id}")
        return record

    def all(self) -> list[PluginRecord]:
        return list(self._records.values())

    def enabled(self) -> list[PluginRecord]:
        return [record for record in self._records.values() if record.manifest.enabled]

    def set_state(self, plugin_id: str, state: PluginState, error: str | None = None) -> None:
        record = self.require(plugin_id)
        record.state = state
        record.error = error

    def clear(self) -> None:
        self._records.clear()
