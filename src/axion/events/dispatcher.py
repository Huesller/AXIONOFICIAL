from __future__ import annotations

from typing import Any

from axion.events.base_event import BaseEvent
from axion.events.event_bus import EventBus, GLOBAL_EVENT_BUS


class EventDispatcher:
    """Small facade used by services that should not depend on bus internals."""

    def __init__(self, event_bus: EventBus = GLOBAL_EVENT_BUS) -> None:
        self.event_bus = event_bus

    def dispatch(self, event: BaseEvent | str, **payload: Any) -> BaseEvent:
        return self.event_bus.publish(event, **payload)

    def dispatch_async(self, event: BaseEvent | str, **payload: Any):
        return self.event_bus.publish_async(event, **payload)
