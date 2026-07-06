from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


def _project_data_dir() -> Path:
    test_data_dir = os.environ.get("AXION_DATA_DIR", "").strip()
    if test_data_dir and os.environ.get("PYTEST_CURRENT_TEST"):
        return Path(test_data_dir).expanduser().resolve()
    return Path(__file__).resolve().parents[3] / "DATA"


@dataclass(frozen=True)
class AppSettings:
    app_name: str = "AXION"
    build: str = "AXION V10 Cleanstart Foundation"
    tagline: str = "Organize. Transforme. Publique."
    app_dir: Path = Path(__file__).resolve().parents[3]

    @property
    def package_dir(self) -> Path:
        return Path(__file__).resolve().parents[1]

    @property
    def default_knowledge_dir(self) -> Path:
        return self.package_dir / "config" / "default_knowledge"

    @property
    def data_dir(self) -> Path:
        data_dir = _project_data_dir()
        self._ensure_data_tree(data_dir)
        return data_dir

    @property
    def root_dir(self) -> Path:
        return self.data_dir

    @property
    def projects_dir(self) -> Path:
        return self._ensure_dir("projects")

    @property
    def asset_library_dir(self) -> Path:
        return self.assets_dir

    @property
    def assets_dir(self) -> Path:
        return self._ensure_dir("assets")

    @property
    def product_thumbs_dir(self) -> Path:
        return self._ensure_dir("assets/product_thumbs")

    @property
    def vehicle_media_dir(self) -> Path:
        return self._ensure_dir("assets/vehicle_media")

    @property
    def brand_logos_dir(self) -> Path:
        return self._ensure_dir("assets/brand_logos")

    @property
    def cache_dir(self) -> Path:
        return self._ensure_dir("cache")

    @property
    def reports_dir(self) -> Path:
        return self._ensure_dir("reports")

    @property
    def backups_dir(self) -> Path:
        return self._ensure_dir("backups")

    @property
    def logs_dir(self) -> Path:
        return self._ensure_dir("logs")

    @property
    def knowledge_dir(self) -> Path:
        return self._ensure_dir("knowledge")


    @property
    def themes_dir(self) -> Path:
        return self._ensure_dir("themes")

    @property
    def plugins_dir(self) -> Path:
        return self._ensure_dir("plugins")

    @property
    def plugins_manifest_name(self) -> str:
        return "plugin.json"

    @property
    def plugins_enabled_file(self) -> Path:
        path = self.plugins_dir / "enabled.json"
        if not path.exists():
            path.write_text("[]\n", encoding="utf-8")
        return path

    @property
    def exports_dir(self) -> Path:
        return self._ensure_dir("exports")

    @property
    def imports_dir(self) -> Path:
        return self._ensure_dir("imports")

    @property
    def temp_dir(self) -> Path:
        return self._ensure_dir("temp")

    @property
    def global_settings_file(self) -> Path:
        path = self.data_dir / "settings.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def set_data_dir(self, path: str | Path) -> Path:
        target = self.data_dir
        self._ensure_data_tree(target)
        return target

    def resolve_knowledge_file(self, filename: str) -> Path:
        user_file = self.knowledge_dir / filename
        if user_file.exists():
            return user_file
        return self.default_knowledge_dir / filename

    def _ensure_dir(self, relative: str) -> Path:
        path = self.data_dir / relative
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _ensure_data_tree(self, data_dir: Path) -> None:
        for folder in (
            "projects",
            "assets/product_thumbs",
            "assets/vehicle_media",
            "assets/brand_logos",
            "cache",
            "logs",
            "pdf/composition",
            "exports",
        ):
            (data_dir / folder).mkdir(parents=True, exist_ok=True)
        self._ensure_settings_file(data_dir)

    def _ensure_settings_file(self, data_dir: Path) -> None:
        settings = data_dir / "settings.json"
        if settings.exists():
            return
        settings.write_text(
            json.dumps(
                {
                    "data_dir": "DATA",
                    "projects": "projects",
                    "assets": "assets",
                    "product_thumbs": "assets/product_thumbs",
                    "vehicle_media": "assets/vehicle_media",
                    "brand_logos": "assets/brand_logos",
                    "pdf_composition": "pdf/composition",
                    "cache": "cache",
                    "exports": "exports",
                    "logs": "logs",
                    "build": self.build,
                    "schema_version": "10.0",
                    "data_version": "10.0",
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )


SETTINGS = AppSettings()
