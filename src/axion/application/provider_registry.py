from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from axion.application.container import CONTAINER, AxionContainer

Provider = Callable[[AxionContainer], AxionContainer | None]


@dataclass
class ProviderRegistry:
    """Ordered provider registry used during application bootstrap."""

    providers: list[Provider] = field(default_factory=list)

    def add(self, provider: Provider) -> "ProviderRegistry":
        if not callable(provider):
            raise TypeError("Provider must be callable")
        if provider not in self.providers:
            self.providers.append(provider)
        return self

    def remove(self, provider: Provider) -> "ProviderRegistry":
        if provider in self.providers:
            self.providers.remove(provider)
        return self

    def clear(self) -> None:
        self.providers.clear()

    def apply(self, container: AxionContainer = CONTAINER) -> AxionContainer:
        for provider in tuple(self.providers):
            provider(container)
        return container


DEFAULT_PROVIDER_REGISTRY = ProviderRegistry()

__all__ = ["Provider", "ProviderRegistry", "DEFAULT_PROVIDER_REGISTRY"]
