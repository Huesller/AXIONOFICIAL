from __future__ import annotations

from pathlib import Path
from typing import Any

from axion.application.container import CONTAINER, AxionContainer


def _load_optional_object(module_name: str, object_name: str) -> Any | None:
    try:
        module = __import__(module_name, fromlist=[object_name])
    except ModuleNotFoundError as exc:
        if exc.name and (exc.name == module_name or module_name.startswith(f"{exc.name}.")):
            return None
        raise
    return getattr(module, object_name, None)


def _settings_plugins_dir(container: AxionContainer) -> Path | None:
    settings = container.resolve("settings") if container.has("settings") else container.settings

    for attr_name in ("plugins_dir", "data_plugins_dir", "axion_plugins_dir"):
        value = getattr(settings, attr_name, None)
        if value is not None:
            path = Path(value)
            path.mkdir(parents=True, exist_ok=True)
            return path

    data_dir = getattr(settings, "data_dir", None) or getattr(settings, "axion_data_dir", None)
    if data_dir is not None:
        path = Path(data_dir) / "plugins"
        path.mkdir(parents=True, exist_ok=True)
        return path

    return None


def _settings_plugin_data_dir(container: AxionContainer, plugins_dir: Path | None) -> Path | None:
    settings = container.resolve("settings") if container.has("settings") else container.settings

    for attr_name in ("plugin_data_dir", "plugins_data_dir"):
        value = getattr(settings, attr_name, None)
        if value is not None:
            path = Path(value)
            path.mkdir(parents=True, exist_ok=True)
            return path

    data_dir = getattr(settings, "data_dir", None) or getattr(settings, "axion_data_dir", None)
    if data_dir is not None:
        path = Path(data_dir) / "plugins_data"
        path.mkdir(parents=True, exist_ok=True)
        return path

    return plugins_dir


def register_plugin_providers(container: AxionContainer = CONTAINER) -> AxionContainer:
    """Register Plugin Engine providers.

    The Plugin Engine is introduced incrementally and must remain compatible
    with the concrete plugin classes currently shipped in ``axion.plugins``.
    Providers therefore instantiate the real constructor contracts instead of
    passing speculative arguments.
    """

    plugins_dir = _settings_plugins_dir(container)
    plugin_data_dir = _settings_plugin_data_dir(container, plugins_dir)

    if plugins_dir is not None and not container.has("plugins_dir"):
        container.register_instance("plugins_dir", plugins_dir)
    if plugin_data_dir is not None and not container.has("plugin_data_dir"):
        container.register_instance("plugin_data_dir", plugin_data_dir)

    plugin_registry_cls = _load_optional_object("axion.plugins.plugin_registry", "PluginRegistry")
    plugin_loader_cls = _load_optional_object("axion.plugins.plugin_loader", "PluginLoader")
    plugin_manager_cls = _load_optional_object("axion.plugins.plugin_manager", "PluginManager")

    if plugin_registry_cls is not None and not container.has("plugin_registry"):
        container.register_singleton("plugin_registry", lambda _: plugin_registry_cls())

    if plugin_loader_cls is not None and not container.has("plugin_loader"):
        container.register_singleton("plugin_loader", lambda _: plugin_loader_cls())

    if plugin_manager_cls is not None and plugins_dir is not None and not container.has("plugin_manager"):
        container.register_singleton(
            "plugin_manager",
            lambda current_container: plugin_manager_cls(
                plugins_dir=current_container.resolve("plugins_dir"),
                data_dir=current_container.resolve_optional("plugin_data_dir"),
                registry=current_container.resolve_optional("plugin_registry"),
                loader=current_container.resolve_optional("plugin_loader"),
                container=current_container,
                event_bus=current_container.resolve_optional("event_bus"),
                logger=current_container.resolve_optional("logger"),
            ),
        )

    return container


__all__ = ["register_plugin_providers"]
