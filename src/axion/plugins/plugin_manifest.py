"""Plugin manifest model and loader."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import json


@dataclass(frozen=True)
class PluginManifest:
    """Immutable metadata loaded from a plugin.json file."""

    plugin_id: str
    name: str
    version: str = "0.1.0"
    description: str = ""
    enabled: bool = True
    entrypoint: str = "manifest.py"
    author: str = ""
    requires: list[str] = field(default_factory=list)
    permissions: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_file(cls, path: str | Path) -> "PluginManifest":
        manifest_path = Path(path)
        data = json.loads(manifest_path.read_text(encoding="utf-8"))

        plugin_id = str(data.get("id") or data.get("plugin_id") or manifest_path.parent.name).strip()
        name = str(data.get("name") or plugin_id).strip()

        if not plugin_id:
            raise ValueError(f"Invalid plugin manifest without id: {manifest_path}")
        if not name:
            raise ValueError(f"Invalid plugin manifest without name: {manifest_path}")

        return cls(
            plugin_id=plugin_id,
            name=name,
            version=str(data.get("version", "0.1.0")),
            description=str(data.get("description", "")),
            enabled=bool(data.get("enabled", True)),
            entrypoint=str(data.get("entrypoint", "manifest.py")),
            author=str(data.get("author", "")),
            requires=list(data.get("requires", [])),
            permissions=list(data.get("permissions", [])),
            raw=dict(data),
        )
