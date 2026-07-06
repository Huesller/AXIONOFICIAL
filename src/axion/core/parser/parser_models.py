from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ParsedStructure:
    automaker: str | None = None
    vehicle: str | None = None
    year_group: str | None = None
    category: str | None = None
    subtype: str | None = None
    modifiers: tuple[str, ...] = field(default_factory=tuple)
    unknown_tokens: tuple[str, ...] = field(default_factory=tuple)
    confidence: int = 0
