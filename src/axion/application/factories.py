from __future__ import annotations

from typing import Any

from axion.application.container import CONTAINER, AxionContainer


class EngineFactory:
    """Typed factory facade over the AXION service container."""

    def __init__(self, container: AxionContainer = CONTAINER) -> None:
        self.container = container

    def asset_engine(self) -> Any:
        return self.container.resolve("asset_engine")

    def render_engine(self) -> Any:
        return self.container.resolve("render_engine")

    def theme_registry(self) -> Any:
        return self.container.resolve("theme_registry")

    def observation_engine(self) -> Any:
        return self.container.resolve("observation_engine")

    def suggestion_engine(self) -> Any:
        return self.container.resolve("suggestion_engine")

    def plugin_manager(self) -> Any:
        return self.container.resolve("plugin_manager")

    def plugin_registry(self) -> Any:
        return self.container.resolve("plugin_registry")

    def plugin_loader(self) -> Any:
        return self.container.resolve("plugin_loader")

    def plugin_context(self) -> Any:
        return self.container.resolve("plugin_context")


__all__ = ["EngineFactory"]
