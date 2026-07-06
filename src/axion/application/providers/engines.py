from __future__ import annotations

from typing import Any

from axion.application.container import CONTAINER, AxionContainer


def _load_object(module_name: str, object_name: str) -> Any:
    module = __import__(module_name, fromlist=[object_name])
    return getattr(module, object_name)


def register_engine_providers(container: AxionContainer = CONTAINER) -> AxionContainer:
    """Register default engine providers.

    Registrations are idempotent and preserve the current concrete
    implementations. Imports stay lazy so optional GUI/PDF dependencies are not
    loaded during container bootstrap unless the dependency is resolved.
    """

    if not container.has("asset_engine"):
        container.register_singleton(
            "asset_engine",
            lambda _: _load_object("axion.engines.asset_engine", "ImageEngine")(),
        )

    if not container.has("theme_registry"):
        container.register_singleton(
            "theme_registry",
            lambda _: _load_object("axion.engines.theme_engine.design.registry", "DESIGN_REGISTRY"),
        )

    if not container.has("catalog_pdf_builder"):
        container.register_singleton(
            "catalog_pdf_builder",
            lambda current_container: _load_object(
                "axion.engines.render_engine.pdf.builders.catalog_pdf_builder",
                "CatalogPdfBuilder",
            )(current_container.resolve("theme_registry")),
        )

    if not container.has("render_engine"):
        container.register_singleton(
            "render_engine",
            lambda current_container: _load_object(
                "axion.engines.render_engine.pdf.engine.pdf_engine",
                "PdfEngine",
            )(current_container.resolve("theme_registry")),
        )

    if not container.has("observation_engine"):
        container.register_singleton(
            "observation_engine",
            lambda _: _load_object("axion.services.observation", "ObservationEngine")(),
        )

    if not container.has("suggestion_engine"):
        container.register_singleton(
            "suggestion_engine",
            lambda _: _load_object("axion.core.intelligence", "SuggestionEngine")(),
        )

    return container


__all__ = ["register_engine_providers"]
