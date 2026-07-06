from __future__ import annotations

from pathlib import Path

from axion.config.settings import SETTINGS


class AxionPaths:
    """Single access point for AXION system paths and DATA paths."""

    @property
    def system_root(self) -> Path:
        return SETTINGS.app_dir

    @property
    def package_root(self) -> Path:
        return SETTINGS.package_dir

    @property
    def data_root(self) -> Path:
        return SETTINGS.data_dir

    @property
    def projects(self) -> Path:
        return SETTINGS.projects_dir

    @property
    def assets(self) -> Path:
        return SETTINGS.asset_library_dir

    @property
    def cache(self) -> Path:
        return SETTINGS.cache_dir

    @property
    def reports(self) -> Path:
        return SETTINGS.reports_dir

    @property
    def backups(self) -> Path:
        return SETTINGS.backups_dir

    @property
    def logs(self) -> Path:
        return SETTINGS.logs_dir

    @property
    def knowledge(self) -> Path:
        return SETTINGS.knowledge_dir


PATHS = AxionPaths()

__all__ = ["AxionPaths", "PATHS"]
