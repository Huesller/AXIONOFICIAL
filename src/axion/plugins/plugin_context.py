"""Runtime context passed to AXION plugins."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class PluginContext:
    """Safe context object exposed to plugins during lifecycle calls."""

    plugin_id: str
    plugin_dir: Path
    data_dir: Path
    config: dict[str, Any]
    container: Any | None = None
    event_bus: Any | None = None
    logger: Any | None = None

    def publish(self, event: Any) -> None:
        """Publish an event when an EventBus is available."""

        if self.event_bus is None:
            return
        publish = getattr(self.event_bus, "publish", None)
        if callable(publish):
            publish(event)

    def resolve(self, key: str, default: Any = None) -> Any:
        """Resolve a dependency from the container when supported."""

        if self.container is None:
            return default

        for method_name in ("resolve", "get", "get_service"):
            method = getattr(self.container, method_name, None)
            if callable(method):
                try:
                    return method(key)
                except Exception:
                    continue

        return default
