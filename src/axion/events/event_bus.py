from __future__ import annotations

from collections import defaultdict
from concurrent.futures import Future, ThreadPoolExecutor
from threading import RLock
from typing import Any, Callable, DefaultDict

from axion.events.base_event import BaseEvent
from axion.events.history import EventHistory

EventHandler = Callable[[BaseEvent], None]


class EventBus:
    """Synchronous/asynchronous in-process event bus.

    The bus is infrastructure only. It does not encode business rules.
    """

    WILDCARD = "*"

    def __init__(self, history: EventHistory | None = None, max_workers: int = 4) -> None:
        self.history = history or EventHistory()
        self._handlers: DefaultDict[str, list[EventHandler]] = defaultdict(list)
        self._once_handlers: DefaultDict[str, list[EventHandler]] = defaultdict(list)
        self._lock = RLock()
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="axion-event")

    def subscribe(self, event_name: str, handler: EventHandler) -> EventHandler:
        self._validate_event_name(event_name)
        with self._lock:
            if handler not in self._handlers[event_name]:
                self._handlers[event_name].append(handler)
        return handler

    def once(self, event_name: str, handler: EventHandler) -> EventHandler:
        self._validate_event_name(event_name)
        with self._lock:
            if handler not in self._once_handlers[event_name]:
                self._once_handlers[event_name].append(handler)
        return handler

    def unsubscribe(self, event_name: str, handler: EventHandler) -> None:
        with self._lock:
            for registry in (self._handlers, self._once_handlers):
                handlers = registry.get(event_name, [])
                if handler in handlers:
                    handlers.remove(handler)

    def publish(self, event: BaseEvent | str, **payload: Any) -> BaseEvent:
        envelope = self._coerce_event(event, payload)
        self.history.append(envelope)

        with self._lock:
            handlers = list(self._handlers.get(envelope.name, []))
            handlers.extend(self._handlers.get(self.WILDCARD, []))
            once_handlers = list(self._once_handlers.pop(envelope.name, []))
            once_handlers.extend(self._once_handlers.pop(self.WILDCARD, []))

        for handler in handlers + once_handlers:
            handler(envelope)

        return envelope

    def publish_async(self, event: BaseEvent | str, **payload: Any) -> Future[BaseEvent]:
        return self._executor.submit(self.publish, event, **payload)

    def clear(self) -> None:
        with self._lock:
            self._handlers.clear()
            self._once_handlers.clear()
        self.history.clear()

    def handlers_for(self, event_name: str) -> list[EventHandler]:
        with self._lock:
            return list(self._handlers.get(event_name, []))

    def shutdown(self, wait: bool = True) -> None:
        self._executor.shutdown(wait=wait)

    @staticmethod
    def _coerce_event(event: BaseEvent | str, payload: dict[str, Any]) -> BaseEvent:
        if isinstance(event, BaseEvent):
            if payload:
                return event.with_payload(**payload)
            return event
        return BaseEvent(name=event, payload=dict(payload))

    @staticmethod
    def _validate_event_name(event_name: str) -> None:
        if not event_name or not isinstance(event_name, str):
            raise ValueError("event_name must be a non-empty string")


GLOBAL_EVENT_BUS = EventBus()
