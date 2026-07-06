from __future__ import annotations

from axion.application.container import CONTAINER, AxionContainer
from axion.config.settings import SETTINGS
from axion.shared.events import GLOBAL_EVENT_BUS
from axion.utils.logger import get_logger


def register_core_providers(container: AxionContainer = CONTAINER) -> AxionContainer:
    """Register configuration, event bus and logger providers."""

    if not container.has("settings"):
        container.register_instance("settings", SETTINGS)
    if not container.has("event_bus"):
        container.register_instance("event_bus", GLOBAL_EVENT_BUS)
    if not container.has("logger_factory"):
        container.register_instance("logger_factory", get_logger)
    if not container.has("logger"):
        container.register_singleton("logger", lambda current_container: current_container.logger("axion"))
    return container


__all__ = ["register_core_providers"]
