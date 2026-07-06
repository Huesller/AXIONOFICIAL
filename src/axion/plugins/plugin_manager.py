"""AXION Plugin Manager."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from axion.shared.events import AxionEvents

from .plugin_context import PluginContext
from .plugin_loader import PluginLoader
from .plugin_registry import PluginRegistry, PluginState


class PluginManager:
    """Coordinates plugin discovery, loading and lifecycle."""

    def __init__(
        self,
        plugins_dir: str | Path,
        data_dir: str | Path | None = None,
        *,
        registry: PluginRegistry | None = None,
        loader: PluginLoader | None = None,
        container: Any | None = None,
        event_bus: Any | None = None,
        logger: Any | None = None,
    ) -> None:
        self.plugins_dir = Path(plugins_dir)
        self.data_dir = Path(data_dir) if data_dir is not None else self.plugins_dir
        self.registry = registry or PluginRegistry()
        self.loader = loader or PluginLoader()
        self.container = container
        self.event_bus = event_bus
        self.logger = logger

    def _log_warning(self, message: str, *args: Any) -> None:
        warning = getattr(self.logger, "warning", None)
        if callable(warning):
            warning(message, *args)

    def _log_exception(self, message: str, *args: Any) -> None:
        exception = getattr(self.logger, "exception", None)
        if callable(exception):
            exception(message, *args)
            return
        error = getattr(self.logger, "error", None)
        if callable(error):
            error(message, *args)



    def _publish(self, event_name: str, **payload: Any) -> None:
        publish = getattr(self.event_bus, "publish", None)
        if callable(publish):
            publish(event_name, **payload)
    def discover(self) -> list[str]:
        self.plugins_dir.mkdir(parents=True, exist_ok=True)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        plugin_ids: list[str] = []
        for manifest, plugin_dir in self.loader.discover(self.plugins_dir):
            self.registry.register(manifest, plugin_dir)
            plugin_ids.append(manifest.plugin_id)
            self._publish(
                AxionEvents.PLUGIN_DISCOVERED,
                plugin_id=manifest.plugin_id,
                plugin_name=manifest.name,
                plugin_dir=str(plugin_dir),
            )

        for manifest_path, error in getattr(self.loader, "discovery_errors", []):
            self._log_warning("AXION plugin manifest ignored: %s (%s)", manifest_path, error)

        return plugin_ids

    def load_all(self) -> list[str]:
        loaded: list[str] = []
        for record in self.registry.enabled():
            try:
                context = PluginContext(
                    plugin_id=record.manifest.plugin_id,
                    plugin_dir=record.plugin_dir,
                    data_dir=self.data_dir / record.manifest.plugin_id,
                    config={},
                    container=self.container,
                    event_bus=self.event_bus,
                    logger=self.logger,
                )
                context.data_dir.mkdir(parents=True, exist_ok=True)
                record.instance = self.loader.create_instance(record, context)

                hook = getattr(record.instance, "load", None)
                if callable(hook):
                    hook()

                self.registry.set_state(record.manifest.plugin_id, PluginState.LOADED)
                loaded.append(record.manifest.plugin_id)
                self._publish(
                    AxionEvents.PLUGIN_LOADED,
                    plugin_id=record.manifest.plugin_id,
                    plugin_name=record.manifest.name,
                )
            except Exception as exc:
                self.registry.set_state(record.manifest.plugin_id, PluginState.FAILED, str(exc))
                self._publish(
                    AxionEvents.PLUGIN_FAILED,
                    plugin_id=record.manifest.plugin_id,
                    plugin_name=record.manifest.name,
                    lifecycle="load",
                    error=str(exc),
                    error_type=exc.__class__.__name__,
                )
                self._log_exception("AXION plugin load failed: %s", record.manifest.plugin_id)
        return loaded

    def start_all(self) -> list[str]:
        started: list[str] = []
        for record in self.registry.enabled():
            if record.instance is None or record.state is not PluginState.LOADED:
                continue
            try:
                hook = getattr(record.instance, "start", None)
                if callable(hook):
                    hook()
                self.registry.set_state(record.manifest.plugin_id, PluginState.STARTED)
                started.append(record.manifest.plugin_id)
                self._publish(
                    AxionEvents.PLUGIN_STARTED,
                    plugin_id=record.manifest.plugin_id,
                    plugin_name=record.manifest.name,
                )
            except Exception as exc:
                self.registry.set_state(record.manifest.plugin_id, PluginState.FAILED, str(exc))
                self._publish(
                    AxionEvents.PLUGIN_FAILED,
                    plugin_id=record.manifest.plugin_id,
                    plugin_name=record.manifest.name,
                    lifecycle="start",
                    error=str(exc),
                    error_type=exc.__class__.__name__,
                )
                self._log_exception("AXION plugin start failed: %s", record.manifest.plugin_id)
        return started

    def stop_all(self) -> list[str]:
        stopped: list[str] = []
        for record in reversed(self.registry.all()):
            if record.instance is None:
                continue
            try:
                hook = getattr(record.instance, "stop", None)
                if callable(hook):
                    hook()
                self.registry.set_state(record.manifest.plugin_id, PluginState.STOPPED)
                stopped.append(record.manifest.plugin_id)
                self._publish(
                    AxionEvents.PLUGIN_STOPPED,
                    plugin_id=record.manifest.plugin_id,
                    plugin_name=record.manifest.name,
                )
            except Exception as exc:
                self.registry.set_state(record.manifest.plugin_id, PluginState.FAILED, str(exc))
                self._publish(
                    AxionEvents.PLUGIN_FAILED,
                    plugin_id=record.manifest.plugin_id,
                    plugin_name=record.manifest.name,
                    lifecycle="stop",
                    error=str(exc),
                    error_type=exc.__class__.__name__,
                )
                self._log_exception("AXION plugin stop failed: %s", record.manifest.plugin_id)
        return stopped

    def unload_all(self) -> None:
        for record in reversed(self.registry.all()):
            if record.instance is None:
                continue
            hook = getattr(record.instance, "unload", None)
            if callable(hook):
                try:
                    hook()
                except Exception:
                    self._log_exception("AXION plugin unload failed: %s", record.manifest.plugin_id)
            record.instance = None
        self.registry.clear()

    def initialize(self) -> list[str]:
        self.discover()
        loaded = self.load_all()
        self.start_all()
        return loaded
