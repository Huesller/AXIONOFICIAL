from __future__ import annotations

from collections import deque
from threading import RLock
from typing import Iterable

from axion.events.base_event import BaseEvent


class EventHistory:
    """Thread-safe bounded event history for diagnostics and tests."""

    def __init__(self, maxlen: int = 500) -> None:
        if maxlen <= 0:
            raise ValueError("maxlen must be greater than zero")
        self._events: deque[BaseEvent] = deque(maxlen=maxlen)
        self._lock = RLock()

    def append(self, event: BaseEvent) -> None:
        with self._lock:
            self._events.append(event)

    def all(self) -> list[BaseEvent]:
        with self._lock:
            return list(self._events)

    def clear(self) -> None:
        with self._lock:
            self._events.clear()

    def by_name(self, event_name: str) -> list[BaseEvent]:
        with self._lock:
            return [event for event in self._events if event.name == event_name]

    def __len__(self) -> int:
        with self._lock:
            return len(self._events)

    def __iter__(self) -> Iterable[BaseEvent]:
        return iter(self.all())
