from __future__ import annotations

from axion.events.base_event import BaseEvent
from axion.events.decorators import once, subscribe
from axion.events.dispatcher import EventDispatcher
from axion.events.event_bus import GLOBAL_EVENT_BUS, EventBus, EventHandler
from axion.events.event_types import (
    ApplicationClosingEvent,
    ApplicationStartedEvent,
    AssetImportedEvent,
    AssetRemovedEvent,
    AxionEvents,
    CatalogUpdatedEvent,
    ImportCompletedEvent,
    ImportFailedEvent,
    ImportStartedEvent,
    KnowledgeUpdatedEvent,
    PdfGeneratedEvent,
    PluginDiscoveredEvent,
    PluginFailedEvent,
    PluginLoadedEvent,
    PluginStartedEvent,
    PluginStoppedEvent,
    ProjectClosedEvent,
    ProjectCreatedEvent,
    ProjectOpenedEvent,
    ProjectSavedEvent,
    SettingsChangedEvent,
    ThemeChangedEvent,
)
from axion.events.history import EventHistory

AxionEvent = BaseEvent

__all__ = [
    "ApplicationClosingEvent",
    "ApplicationStartedEvent",
    "AssetImportedEvent",
    "AssetRemovedEvent",
    "AxionEvent",
    "AxionEvents",
    "BaseEvent",
    "CatalogUpdatedEvent",
    "EventBus",
    "EventDispatcher",
    "EventHandler",
    "EventHistory",
    "GLOBAL_EVENT_BUS",
    "ImportCompletedEvent",
    "ImportFailedEvent",
    "ImportStartedEvent",
    "KnowledgeUpdatedEvent",
    "PdfGeneratedEvent",
    "PluginDiscoveredEvent",
    "PluginFailedEvent",
    "PluginLoadedEvent",
    "PluginStartedEvent",
    "PluginStoppedEvent",
    "ProjectClosedEvent",
    "ProjectCreatedEvent",
    "ProjectOpenedEvent",
    "ProjectSavedEvent",
    "SettingsChangedEvent",
    "ThemeChangedEvent",
    "once",
    "subscribe",
]
