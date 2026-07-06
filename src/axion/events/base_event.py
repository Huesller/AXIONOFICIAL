from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


@dataclass(frozen=True)
class BaseEvent:
    """Immutable event envelope used by AXION internal communication."""

    name: str
    payload: dict[str, Any] = field(default_factory=dict)
    event_id: str = field(default_factory=lambda: str(uuid4()))
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    source: str | None = None

    def with_payload(self, **payload: Any) -> "BaseEvent":
        merged = dict(self.payload)
        merged.update(payload)
        return BaseEvent(name=self.name, payload=merged, source=self.source)
