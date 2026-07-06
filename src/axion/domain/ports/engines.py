from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol


class AssetEnginePort(Protocol):
    """Boundary expected from any Asset Engine implementation."""

    def resolve_asset(self, *args: Any, **kwargs: Any) -> Any: ...


class RenderEnginePort(Protocol):
    """Boundary expected from any Render Engine implementation."""

    def build(self, *args: Any, **kwargs: Any) -> Any: ...


class ThemeEnginePort(Protocol):
    """Boundary expected from any Theme Engine implementation."""

    def get_theme(self, name: str) -> Any: ...


class WorkerEnginePort(Protocol):
    """Boundary expected from any Worker Engine implementation."""

    def submit(self, *args: Any, **kwargs: Any) -> Any: ...


class SettingsPort(Protocol):
    data_dir: Path
    projects_dir: Path
    asset_library_dir: Path
    cache_dir: Path
    reports_dir: Path
    backups_dir: Path
    logs_dir: Path
    knowledge_dir: Path
