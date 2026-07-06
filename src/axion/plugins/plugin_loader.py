"""Discovery and loading for AXION plugins."""

from __future__ import annotations

from importlib import util
from pathlib import Path
from types import ModuleType
from typing import Any

from .plugin_api import PluginAPI
from .plugin_context import PluginContext
from .plugin_manifest import PluginManifest
from .plugin_registry import PluginRecord


class PluginLoader:
    """Discovers plugin manifests and instantiates plugin entrypoints."""

    def __init__(self) -> None:
        self.discovery_errors: list[tuple[Path, str]] = []

    def discover(self, plugins_dir: str | Path) -> list[tuple[PluginManifest, Path]]:
        root = Path(plugins_dir)
        self.discovery_errors.clear()

        if not root.exists():
            return []

        discovered: list[tuple[PluginManifest, Path]] = []
        for manifest_path in sorted(root.glob("*/plugin.json")):
            try:
                manifest = PluginManifest.from_file(manifest_path)
            except Exception as exc:
                self.discovery_errors.append((manifest_path, str(exc)))
                continue
            discovered.append((manifest, manifest_path.parent))
        return discovered

    def load_module(self, module_path: str | Path, module_name: str) -> ModuleType:
        path = Path(module_path)
        spec = util.spec_from_file_location(module_name, path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load plugin module: {path}")

        module = util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def create_instance(self, record: PluginRecord, context: PluginContext) -> Any:
        entrypoint_path = record.plugin_dir / record.manifest.entrypoint

        if not entrypoint_path.exists():
            return PluginAPI(context)

        module = self.load_module(
            entrypoint_path,
            f"axion_plugin_{record.manifest.plugin_id}",
        )

        factory = getattr(module, "create_plugin", None)
        if callable(factory):
            return factory(context)

        plugin_class = getattr(module, "Plugin", None)
        if plugin_class is not None:
            return plugin_class(context)

        return PluginAPI(context)
