from __future__ import annotations

from pathlib import Path

from axion.core.workspace.workspace import Workspace
from axion.engines.theme_engine.design.registry import DESIGN_REGISTRY, DesignRegistry
from axion.engines.render_engine.pdf.builders.catalog_pdf_builder import CatalogPdfBuilder
from axion.engines.render_engine.pdf.engine.pdf_document import PdfDocument
from axion.engines.render_engine.pdf.engine.pdf_engine import PdfEngine
from axion.shared.events import AxionEvents, EventBus, GLOBAL_EVENT_BUS
from axion.services.pdf.composition import (
    CatalogCompositionProfileRegistry,
    CatalogCompositionProfileRepository,
    LiveCatalogComposer,
    VehicleMediaService,
    build_default_registry,
)


class PdfService:
    def __init__(
        self,
        registry: DesignRegistry | None = None,
        composition_profiles: CatalogCompositionProfileRegistry | None = None,
        composition_repository: CatalogCompositionProfileRepository | None = None,
        builder: CatalogPdfBuilder | None = None,
        engine: PdfEngine | None = None,
        event_bus: EventBus | None = None,
        vehicle_media_service: VehicleMediaService | None = None,
    ) -> None:
        self.registry = registry or DESIGN_REGISTRY
        self.composition_repository = composition_repository or CatalogCompositionProfileRepository()
        self.composition_profiles = composition_profiles or self._build_runtime_profile_registry()
        self.builder = builder or CatalogPdfBuilder(self.registry)
        self.engine = engine or PdfEngine(self.registry)
        self.event_bus = event_bus or GLOBAL_EVENT_BUS
        self.vehicle_media_service = vehicle_media_service or VehicleMediaService()

    def resolve_composition_profile(self, profile_id: str | None = None):
        """Resolve a PDF composition profile with safe fallback to current behavior."""

        return self.composition_profiles.get(profile_id)

    def export_catalog_pdf(self, workspace: Workspace, project_path: Path, output_path: Path | None = None) -> Path:
        if output_path is None:
            export_dir = project_path.parent / "exports"
            safe_name = "".join(ch if ch.isalnum() or ch in "-_ " else "_" for ch in workspace.project.name).strip() or "catalogo"
            output_path = export_dir / f"{safe_name}.pdf"
        document = self.build_document(workspace)
        rendered_path = self.engine.render(document, output_path)
        self.event_bus.publish(
            AxionEvents.PDF_GENERATED,
            project_id=workspace.project.project_id,
            project_name=workspace.project.name,
            path=str(rendered_path),
            pages=len(document.pages),
        )
        return rendered_path

    def build_document(self, workspace: Workspace) -> PdfDocument:
        self._ensure_composition_runtime_settings(workspace)
        self._ensure_media_runtime_settings(workspace)
        return self.builder.build_from_workspace(workspace)

    def _ensure_composition_runtime_settings(self, workspace: Workspace) -> None:
        """Ensure exported PDFs consume the active CompositionProfile.

        UI sessions already write a runtime snapshot. This fallback covers
        reloaded projects where only the profile id was persisted.
        """
        settings = getattr(workspace, "settings", None)
        if not isinstance(settings, dict):
            return
        profile_id = str(settings.get(LiveCatalogComposer.WORKSPACE_PROFILE_KEY) or "").strip()
        if not profile_id:
            return
        if settings.get("pdf_composition_runtime_enabled") and settings.get("pdf_composition_profile_snapshot"):
            return
        profile = self.resolve_composition_profile(profile_id)
        composer = LiveCatalogComposer(repository=self.composition_repository, active_profile_id=profile.id)
        settings.update(composer.render_settings_for_profile(profile))


    def _ensure_media_runtime_settings(self, workspace: Workspace) -> None:
        """Attach persisted vehicle/brand media to Preview/PDF settings.

        The renderer consumes only workspace.settings. This keeps Preview and PDF
        on the same pipeline while allowing Composer buttons to persist assets in
        VehicleMediaRepository.
        """

        settings = getattr(workspace, "settings", None)
        if not isinstance(settings, dict):
            return
        runtime_settings = self.vehicle_media_service.runtime_settings()
        media_keys = (
            "vehicle_images",
            "vehicle_thumbs",
            "vehicle_prompts",
            "brand_logos",
            "brand_logo_prompts",
        )
        for key in media_keys:
            incoming = runtime_settings.get(key)
            if not isinstance(incoming, dict):
                continue
            if not incoming:
                settings.setdefault(key, dict(settings.get(key) or {}))
                continue
            merged = dict(settings.get(key) or {})
            merged.update(incoming)
            settings[key] = merged
        settings["vehicle_media_runtime_enabled"] = bool(
            runtime_settings.get("vehicle_media_runtime_enabled")
            or settings.get("vehicle_images")
            or settings.get("brand_logos")
        )

    def _build_runtime_profile_registry(self) -> CatalogCompositionProfileRegistry:
        registry = build_default_registry()
        for profile in self.composition_repository.list_profiles():
            registry.register(profile)
        return registry
