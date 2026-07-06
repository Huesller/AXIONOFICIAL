from __future__ import annotations

from typing import Any
import inspect

from axion.application.container import CONTAINER, AxionContainer


def _load_object(module_name: str, object_name: str) -> Any:
    module = __import__(module_name, fromlist=[object_name])
    return getattr(module, object_name)


def _build_pdf_service(container: AxionContainer) -> Any:
    service_cls = _load_object("axion.services.pdf.pdf_service", "PdfService")
    repository_cls = _load_object(
        "axion.services.pdf.composition",
        "CatalogCompositionProfileRepository",
    )
    registry_builder = _load_object(
        "axion.services.pdf.composition",
        "build_default_registry",
    )

    composition_repository = container.resolve_optional("pdf_composition_repository")
    if composition_repository is None:
        composition_repository = repository_cls()

    composition_profiles = container.resolve_optional("pdf_composition_profiles")
    if composition_profiles is None:
        composition_profiles = registry_builder()
        for profile in composition_repository.list_profiles():
            composition_profiles.register(profile)

    return service_cls(
        registry=container.resolve_optional("theme_registry"),
        composition_repository=composition_repository,
        composition_profiles=composition_profiles,
        builder=container.resolve_optional("catalog_pdf_builder"),
        engine=container.resolve_optional("render_engine"),
        event_bus=container.resolve_optional("event_bus"),
    )


def _build_service(container: AxionContainer, module_name: str, class_name: str) -> Any:
    service_cls = _load_object(module_name, class_name)
    signature = inspect.signature(service_cls)
    if "event_bus" in signature.parameters and container.has("event_bus"):
        return service_cls(event_bus=container.resolve("event_bus"))
    return service_cls()


def register_service_providers(container: AxionContainer = CONTAINER) -> AxionContainer:
    """Register application service providers.

    This centralizes service construction while keeping the same concrete
    services used by the legacy controller.
    """

    if not container.has("pdf_composition_repository"):
        container.register_singleton(
            "pdf_composition_repository",
            lambda _: _load_object(
                "axion.services.pdf.composition",
                "CatalogCompositionProfileRepository",
            )(),
        )

    if not container.has("pdf_composition_profiles"):
        container.register_singleton(
            "pdf_composition_profiles",
            lambda current_container: _build_pdf_composition_profiles(current_container),
        )

    registrations = {
        "project_service": ("axion.services.projects.project_service", "ProjectService"),
        "catalog_service": ("axion.services.catalog.catalog_service", "CatalogService"),
        "catalog_diagnostics": ("axion.services.catalog.catalog_diagnostics", "CatalogDiagnostics"),
        "import_service": ("axion.services.imports.import_service", "ImportService"),
        "suggestion_report_writer": ("axion.core.intelligence.suggestion_report", "SuggestionReportWriter"),
    }

    for name, (module_name, class_name) in registrations.items():
        if not container.has(name):
            container.register_singleton(
                name,
                lambda current_container, module_name=module_name, class_name=class_name: _build_service(
                    current_container,
                    module_name,
                    class_name,
                ),
            )

    if not container.has("pdf_service"):
        container.register_singleton("pdf_service", _build_pdf_service)

    return container


def _build_pdf_composition_profiles(container: AxionContainer) -> Any:
    registry_builder = _load_object(
        "axion.services.pdf.composition",
        "build_default_registry",
    )
    repository = container.resolve("pdf_composition_repository")
    registry = registry_builder()
    for profile in repository.list_profiles():
        registry.register(profile)
    return registry


__all__ = ["register_service_providers"]
