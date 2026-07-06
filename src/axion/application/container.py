from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Generic, Iterable, TypeVar

from axion.config.settings import AppSettings, SETTINGS
from axion.shared.events import EventBus, GLOBAL_EVENT_BUS
from axion.utils.logger import get_logger

T = TypeVar("T")
Factory = Callable[["AxionContainer"], T]


@dataclass(frozen=True)
class DependencyRegistration(Generic[T]):
    """Registration metadata for a dependency provider."""

    name: str
    factory: Factory[T]
    singleton: bool = True


@dataclass
class AxionContainer:
    """Lightweight dependency injection container for AXION V10.

    This container intentionally stays small. It centralizes object creation
    without introducing a third-party framework and without changing existing
    business behavior. Legacy code may continue importing concrete classes,
    while application code can resolve dependencies through this boundary.
    """

    settings: AppSettings = SETTINGS
    event_bus: EventBus = GLOBAL_EVENT_BUS
    _registrations: dict[str, DependencyRegistration[Any]] = field(default_factory=dict)
    _instances: dict[str, Any] = field(default_factory=dict)

    def register_factory(self, name: str, factory: Factory[T], *, singleton: bool = True) -> None:
        """Register a dependency factory.

        Re-registering a name replaces the provider. If an old singleton was
        already created, it is invalidated so future resolves use the new
        provider. This makes test setup and hotfix stages deterministic.
        """

        self._validate_name(name)
        if not callable(factory):
            raise TypeError(f"Factory for dependency '{name}' must be callable")

        self._registrations[name] = DependencyRegistration(name=name, factory=factory, singleton=singleton)
        self._instances.pop(name, None)

    def register_singleton(self, name: str, factory: Factory[T]) -> None:
        self.register_factory(name, factory, singleton=True)

    def register_transient(self, name: str, factory: Factory[T]) -> None:
        self.register_factory(name, factory, singleton=False)

    def register_instance(self, name: str, instance: T) -> None:
        self._validate_name(name)
        self._instances[name] = instance
        self._registrations[name] = DependencyRegistration(
            name=name,
            factory=lambda _container: instance,
            singleton=True,
        )

    def has(self, name: str) -> bool:
        self._validate_name(name)
        return name in self._registrations or name in self._instances

    def registered_names(self) -> tuple[str, ...]:
        return tuple(sorted(set(self._registrations) | set(self._instances)))

    def resolve(self, name: str) -> Any:
        self._validate_name(name)

        if name in self._instances:
            return self._instances[name]

        registration = self._registrations.get(name)
        if registration is None:
            raise KeyError(f"Dependency not registered: {name}")

        instance = registration.factory(self)
        if registration.singleton:
            self._instances[name] = instance
        return instance

    def resolve_optional(self, name: str, default: Any = None) -> Any:
        """Resolve a dependency if it exists, otherwise return default."""

        return self.resolve(name) if self.has(name) else default

    def require(self, name: str) -> Any:
        """Resolve a required dependency with a clearer error message."""

        try:
            return self.resolve(name)
        except KeyError as exc:
            raise RuntimeError(f"Required AXION dependency is missing: {name}") from exc

    def resolve_many(self, names: Iterable[str]) -> dict[str, Any]:
        return {name: self.resolve(name) for name in names}

    def reset_instances(self) -> None:
        self._instances.clear()

    def clear(self) -> None:
        self._registrations.clear()
        self._instances.clear()

    def logger(self, name: str = "axion") -> Any:
        return get_logger(name)

    @staticmethod
    def _validate_name(name: str) -> None:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Dependency name must be a non-empty string")


CONTAINER = AxionContainer()

__all__ = ["AxionContainer", "CONTAINER", "DependencyRegistration", "Factory"]
