from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from axion.engines.theme_engine.manifest import ThemeManifest


@dataclass(frozen=True, slots=True)
class ThemeRuntime:
    """Validated collection of AXION theme manifests."""

    manifests: tuple[ThemeManifest, ...]

    def __post_init__(self) -> None:
        names: set[str] = set()
        for manifest in self.manifests:
            manifest.validate()
            if manifest.name in names:
                raise ValueError(f"Duplicate theme manifest name: {manifest.name}")
            names.add(manifest.name)

    @classmethod
    def from_iterable(cls, manifests: Iterable[ThemeManifest]) -> "ThemeRuntime":
        return cls(tuple(manifests))

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(manifest.name for manifest in self.manifests)

    @property
    def client_themes(self) -> dict[str, dict]:
        return {manifest.name: manifest.client_payload() for manifest in self.manifests}

    @property
    def pdf_themes(self) -> dict[str, dict]:
        return {manifest.name: manifest.pdf_payload() for manifest in self.manifests}

    @property
    def aliases(self) -> dict[str, str]:
        values: dict[str, str] = {}
        for manifest in self.manifests:
            values[manifest.id] = manifest.name
            for alias in manifest.aliases:
                values[alias] = manifest.name
        return values
