from __future__ import annotations

from typing import Callable

from axion.events.base_event import BaseEvent
from axion.events.event_bus import EventBus, GLOBAL_EVENT_BUS

EventHandler = Callable[[BaseEvent], None]


def subscribe(event_name: str, bus: EventBus = GLOBAL_EVENT_BUS) -> Callable[[EventHandler], EventHandler]:
    def decorator(handler: EventHandler) -> EventHandler:
        bus.subscribe(event_name, handler)
        return handler
    return decorator


def once(event_name: str, bus: EventBus = GLOBAL_EVENT_BUS) -> Callable[[EventHandler], EventHandler]:
    def decorator(handler: EventHandler) -> EventHandler:
        bus.once(event_name, handler)
        return handler
    return decorator
