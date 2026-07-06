from __future__ import annotations

from axion.events.base_event import BaseEvent


class AxionEvents:
    APPLICATION_STARTED = "application.started"
    APPLICATION_CLOSING = "application.closing"
    PROJECT_CREATED = "project.created"
    PROJECT_OPENED = "project.opened"
    PROJECT_SAVED = "project.saved"
    PROJECT_CLOSED = "project.closed"
    SETTINGS_CHANGED = "settings.changed"
    ASSET_IMPORTED = "asset.imported"
    ASSET_REMOVED = "asset.removed"
    THEME_CHANGED = "theme.changed"
    KNOWLEDGE_UPDATED = "knowledge.updated"
    SUGGESTION_GENERATED = "suggestion.generated"
    OBSERVATION_CREATED = "observation.created"
    WORKER_STARTED = "worker.started"
    WORKER_FINISHED = "worker.finished"
    IMPORT_STARTED = "import.started"
    IMPORT_COMPLETED = "import.completed"
    IMPORT_FAILED = "import.failed"
    CATALOG_UPDATED = "catalog.updated"
    PDF_GENERATED = "pdf.generated"
    PLUGIN_DISCOVERED = "plugin.discovered"
    PLUGIN_LOADED = "plugin.loaded"
    PLUGIN_STARTED = "plugin.started"
    PLUGIN_STOPPED = "plugin.stopped"
    PLUGIN_FAILED = "plugin.failed"
    SHUTDOWN = "application.shutdown"


class ApplicationStartedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.APPLICATION_STARTED, payload)


class ApplicationClosingEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.APPLICATION_CLOSING, payload)


class ProjectCreatedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.PROJECT_CREATED, payload)


class ProjectOpenedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.PROJECT_OPENED, payload)


class ProjectSavedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.PROJECT_SAVED, payload)


class ProjectClosedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.PROJECT_CLOSED, payload)


class SettingsChangedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.SETTINGS_CHANGED, payload)


class AssetImportedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.ASSET_IMPORTED, payload)


class AssetRemovedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.ASSET_REMOVED, payload)


class ThemeChangedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.THEME_CHANGED, payload)


class KnowledgeUpdatedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.KNOWLEDGE_UPDATED, payload)


class ImportStartedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.IMPORT_STARTED, payload)


class ImportCompletedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.IMPORT_COMPLETED, payload)


class ImportFailedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.IMPORT_FAILED, payload)


class CatalogUpdatedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.CATALOG_UPDATED, payload)


class PdfGeneratedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.PDF_GENERATED, payload)


class PluginDiscoveredEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.PLUGIN_DISCOVERED, payload)


class PluginLoadedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.PLUGIN_LOADED, payload)


class PluginStartedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.PLUGIN_STARTED, payload)


class PluginStoppedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.PLUGIN_STOPPED, payload)


class PluginFailedEvent(BaseEvent):
    def __init__(self, **payload):
        super().__init__(AxionEvents.PLUGIN_FAILED, payload)
