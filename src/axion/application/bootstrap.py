from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from axion.application.container import CONTAINER, AxionContainer
from axion.application.provider_registry import DEFAULT_PROVIDER_REGISTRY, ProviderRegistry
from axion.application.providers.core import register_core_providers
from axion.application.providers.engines import register_engine_providers
from axion.application.providers.plugins import register_plugin_providers
from axion.application.providers.services import register_service_providers


CORE_RUNTIME_DEPENDENCIES: tuple[str, ...] = (
    "settings",
    "event_bus",
    "logger_factory",
    "logger",
)

PLUGIN_RUNTIME_DEPENDENCIES: tuple[str, ...] = (
    "plugins_dir",
    "plugin_data_dir",
    "plugin_registry",
    "plugin_loader",
    "plugin_manager",
)


class BootstrapError(RuntimeError):
    """Raised when AXION cannot complete its runtime bootstrap."""


@dataclass(frozen=True)
class BootstrapValidation:
    """Result of dependency validation after provider registration."""

    missing: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.missing

    def raise_if_invalid(self, *, scope: str) -> None:
        if self.ok:
            return
        missing = ", ".join(self.missing)
        raise BootstrapError(f"AXION bootstrap validation failed for {scope}: missing {missing}")


def build_default_provider_registry() -> ProviderRegistry:
    """Build the ordered provider registry used by the desktop runtime.

    Provider order is intentional:
    1. core providers expose settings, event bus and logging;
    2. engine providers expose infrastructure engines;
    3. service providers expose application services;
    4. plugin providers expose optional plugin infrastructure.

    The registry remains idempotent because ProviderRegistry.add() avoids
    duplicate provider entries.
    """

    return (
        DEFAULT_PROVIDER_REGISTRY
        .add(register_core_providers)
        .add(register_engine_providers)
        .add(register_service_providers)
        .add(register_plugin_providers)
    )


def validate_dependencies(container: AxionContainer, names: Iterable[str]) -> BootstrapValidation:
    """Validate that required dependency names are registered in the container."""

    missing = tuple(name for name in names if not container.has(name))
    return BootstrapValidation(missing=missing)


def _bootstrap_logger(container: AxionContainer) -> Any | None:
    return container.resolve_optional("logger") if container.has("logger") else None


def _log_exception(logger: Any | None, message: str, exc: BaseException) -> None:
    if logger is None:
        return
    error = getattr(logger, "exception", None)
    if callable(error):
        error("%s: %s", message, exc)
        return
    fallback = getattr(logger, "error", None)
    if callable(fallback):
        fallback("%s: %s", message, exc)


def register_default_providers(container: AxionContainer = CONTAINER) -> AxionContainer:
    """Register all default providers for the AXION V10 desktop runtime."""

    registry = build_default_provider_registry()
    registry.apply(container)
    validate_dependencies(container, CORE_RUNTIME_DEPENDENCIES).raise_if_invalid(scope="core runtime")
    return container


def bootstrap_application(container: AxionContainer = CONTAINER, *, start_plugins: bool = False) -> AxionContainer:
    """Bootstrap the application container.

    This function registers the V10 provider sequence and validates the
    required operational dependencies. Plugin startup stays opt-in, but plugin
    infrastructure registration is validated so runtime failures are detected
    before the desktop shell starts serving a client session.
    """

    try:
        register_default_providers(container)
        validate_dependencies(container, PLUGIN_RUNTIME_DEPENDENCIES).raise_if_invalid(scope="plugin runtime")
        if start_plugins:
            initialize_plugins(container)
        return container
    except Exception as exc:
        _log_exception(_bootstrap_logger(container), "AXION bootstrap failed", exc)
        raise


def initialize_plugins(container: AxionContainer = CONTAINER) -> Any | None:
    """Initialize the Plugin Engine if it is available.

    The concrete PluginManager exposes initialize(), discover(), load_all() and
    start_all(). This adapter preserves compatibility with older lifecycle
    shapes while surfacing fatal manager-resolution failures through BootstrapError.
    Individual plugin failures remain isolated inside PluginManager.
    """

    try:
        plugin_manager = container.resolve_optional("plugin_manager")
    except Exception as exc:
        _log_exception(_bootstrap_logger(container), "AXION plugin manager resolution failed", exc)
        raise BootstrapError("AXION plugin manager resolution failed") from exc

    if plugin_manager is None:
        return None

    try:
        initialize = getattr(plugin_manager, "initialize", None)
        if callable(initialize):
            initialize()
            return plugin_manager

        lifecycle = (
            ("discover",),
            ("load_all", "load"),
            ("start_all", "start"),
        )
        for method_names in lifecycle:
            for method_name in method_names:
                method = getattr(plugin_manager, method_name, None)
                if callable(method):
                    method()
                    break
        return plugin_manager
    except Exception as exc:
        _log_exception(_bootstrap_logger(container), "AXION plugin initialization failed", exc)
        raise BootstrapError("AXION plugin initialization failed") from exc


__all__ = [
    "BootstrapError",
    "BootstrapValidation",
    "CORE_RUNTIME_DEPENDENCIES",
    "PLUGIN_RUNTIME_DEPENDENCIES",
    "bootstrap_application",
    "build_default_provider_registry",
    "initialize_plugins",
    "register_default_providers",
    "validate_dependencies",
]
