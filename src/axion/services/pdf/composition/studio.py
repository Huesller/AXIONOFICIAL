from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

from axion.core.workspace.workspace import Workspace
from axion.services.pdf.composition.models import (
    CatalogPolicy,
    CompositionProfile,
    ImageStrategy,
    LayoutStrategy,
    PromptProfile,
)
from axion.services.pdf.composition.registry import DEFAULT_PROFILE_ID
from axion.services.pdf.composition.repository import CatalogCompositionProfileRepository, safe_profile_id
from axion.services.pdf.composition.vehicle_media import VehicleMediaService


class LiveCatalogComposer:
    """Application service for editing catalog composition profiles.

    The Studio edits CompositionProfile objects only. Rendering, Core,
    subscription logic and PDF generation stay outside this class.
    """

    WORKSPACE_PROFILE_KEY = "pdf_composition_profile_id"
    OFFICIAL_APPEARANCE_PROFILE = "axion_premium"
    APPEARANCE_ALIASES = {
        "",
        "current_behavior",
        "editorial",
        "luxury",
        "dark",
        "minimal",
        "performance",
        "magazine",
        "motorsport",
        "modern",
        "classic",
        "premium",
        "industrial",
        "compact",
        "axion premium",
    }

    def __init__(
        self,
        repository: CatalogCompositionProfileRepository | None = None,
        active_profile_id: str | None = None,
        vehicle_media_service: VehicleMediaService | None = None,
    ) -> None:
        self.repository = repository or CatalogCompositionProfileRepository()
        self.vehicle_media_service = vehicle_media_service or VehicleMediaService()
        self.active_profile_id = active_profile_id or DEFAULT_PROFILE_ID
        self._active_profile = self._load_or_default(self.active_profile_id)

    @property
    def active_profile(self) -> CompositionProfile:
        return self._active_profile

    def list_profiles(self) -> tuple[CompositionProfile, ...]:
        return self.repository.list_profiles()

    def select_profile(self, profile_id: str | None) -> CompositionProfile:
        self.active_profile_id = profile_id or DEFAULT_PROFILE_ID
        self._active_profile = self._load_or_default(self.active_profile_id)
        return self._active_profile

    def create_profile(self, name: str, base_profile_id: str | None = None) -> CompositionProfile:
        base = self._load_or_default(base_profile_id or self.active_profile.id)
        new_id = safe_profile_id(name)
        existing_ids = {profile.id for profile in self.repository.list_profiles()}
        candidate = new_id
        index = 2
        while candidate in existing_ids:
            candidate = f"{new_id}_{index}"
            index += 1
        profile = base.with_updates(
            id=candidate,
            name=name.strip() or "Novo catálogo",
            metadata={**dict(base.metadata), "created_from": base.id},
        )
        self.repository.save(profile)
        return self.select_profile(profile.id)

    def duplicate_active(self, new_name: str | None = None) -> CompositionProfile:
        name = (new_name or f"{self.active_profile.name} - cópia").strip()
        duplicate = self.repository.duplicate(self.active_profile.id, safe_profile_id(name), name)
        return self.select_profile(duplicate.id)

    def update_policy(self, **flags: bool) -> CompositionProfile:
        policy = self.active_profile.policy.with_updates(**flags)
        return self._replace_active(policy=policy)

    def update_appearance(self, appearance_profile: str) -> CompositionProfile:
        return self._replace_active(appearance_profile=self._normalize_appearance_profile(appearance_profile))

    def update_layout(self, layout_strategy: LayoutStrategy | str) -> CompositionProfile:
        return self._replace_active(layout_strategy=_enum_value(LayoutStrategy, layout_strategy, LayoutStrategy.CURRENT_BEHAVIOR))

    def update_category_image(self, strategy: ImageStrategy | str) -> CompositionProfile:
        return self._replace_active(category_image_strategy=_enum_value(ImageStrategy, strategy, ImageStrategy.CURRENT_BEHAVIOR))

    def update_product_image(self, strategy: ImageStrategy | str) -> CompositionProfile:
        return self._replace_active(product_image_strategy=_enum_value(ImageStrategy, strategy, ImageStrategy.CURRENT_BEHAVIOR))

    def update_prompt_profile(self, prompt_profile: PromptProfile | str) -> CompositionProfile:
        return self._replace_active(prompt_profile=_enum_value(PromptProfile, prompt_profile, PromptProfile.CURRENT_BEHAVIOR))

    def update_identity(self, name: str | None = None, description: str | None = None) -> CompositionProfile:
        changes: dict[str, Any] = {}
        if name is not None:
            changes["name"] = name.strip() or self.active_profile.name
        if description is not None:
            changes["description"] = description.strip()
        return self._replace_active(**changes)


    def prompt_for_vehicle(self, automaker: str, vehicle: str) -> str:
        return self.vehicle_media_service.prompt_for_vehicle(automaker, vehicle)

    def set_vehicle_prompt(self, automaker: str, vehicle: str, prompt: str):
        return self.vehicle_media_service.set_vehicle_prompt(automaker, vehicle, prompt)

    def import_vehicle_image(self, automaker: str, vehicle: str, source_path: Path):
        return self.vehicle_media_service.import_vehicle_image(automaker, vehicle, source_path)

    def remove_vehicle_image(self, automaker: str, vehicle: str):
        return self.vehicle_media_service.remove_vehicle_image(automaker, vehicle)

    def generate_vehicle_image(self, automaker: str, vehicle: str, prompt: str | None = None):
        return self.vehicle_media_service.generate_vehicle_image(automaker, vehicle, prompt)

    def prompt_for_brand_logo(self, brand: str) -> str:
        return self.vehicle_media_service.prompt_for_brand_logo(brand)

    def set_brand_prompt(self, brand: str, prompt: str):
        return self.vehicle_media_service.set_brand_prompt(brand, prompt)

    def import_brand_logo(self, brand: str, source_path: Path):
        return self.vehicle_media_service.import_brand_logo(brand, source_path)


    def save_active(self) -> Path:
        return self.repository.save(self.active_profile)

    def apply_to_workspace(self, workspace: Workspace) -> None:
        """Apply the active composition profile as runtime render settings.

        The profile id remains the stable reference, while a normalized snapshot
        makes Preview/PDF rendering deterministic even before a project reload.
        """
        profile = self.active_profile
        runtime_settings = self.render_settings_for_profile(profile)
        workspace.settings[self.WORKSPACE_PROFILE_KEY] = profile.id
        workspace.settings.update(runtime_settings)
        workspace.settings.update(self.vehicle_media_service.runtime_settings())

    def render_settings_for_profile(self, profile: CompositionProfile | None = None) -> dict[str, Any]:
        """Translate a CompositionProfile into renderer-consumable settings.

        B1 keeps this adapter close to the composer so the UI, Preview and PDF
        share the same Profile -> Renderer contract without teaching layouts
        about repository or workspace concerns.
        """
        profile = profile or self.active_profile
        policy = profile.policy.to_dict()
        settings: dict[str, Any] = {
            "pdf_composition_runtime_enabled": True,
            "pdf_composition_profile_id": profile.id,
            "pdf_composition_profile_snapshot": profile.to_dict(),
            "pdf_composition_policy": policy,
            "pdf_composition_layout_strategy": profile.layout_strategy.value,
            "pdf_composition_appearance_profile": profile.appearance_profile,
            "pdf_composition_category_image_strategy": profile.category_image_strategy.value,
            "pdf_composition_product_image_strategy": profile.product_image_strategy.value,
            "pdf_composition_prompt_profile": profile.prompt_profile.value,
            "pdf_show_category_image": bool(policy.get("show_category_image", False)),
            "pdf_show_category_description": bool(policy.get("show_category_description", False)),
            "pdf_show_category_banner": bool(policy.get("show_category_banner", False)),
            "pdf_show_product_image": bool(policy.get("show_product_image", True)),
            "pdf_show_vehicle_on_category": bool(policy.get("show_vehicle_on_category", True)),
            "pdf_show_vehicle_on_product": bool(policy.get("show_vehicle_on_product", False)),
            "pdf_show_price": bool(policy.get("show_price", True)),
            "pdf_show_code": bool(policy.get("show_code", True)),
            "pdf_show_brand": bool(policy.get("show_brand", True)),
            "pdf_show_application": bool(policy.get("show_application", True)),
        }
        settings.update(self.vehicle_media_service.runtime_settings())
        settings.update(self._appearance_render_settings(profile.appearance_profile))
        settings.update(self._layout_render_settings(profile.layout_strategy))
        return settings

    @staticmethod
    def _normalize_appearance_profile(appearance_profile: str | None) -> str:
        normalized = str(appearance_profile or "").strip().casefold()
        if normalized in LiveCatalogComposer.APPEARANCE_ALIASES:
            return LiveCatalogComposer.OFFICIAL_APPEARANCE_PROFILE
        return str(appearance_profile or LiveCatalogComposer.OFFICIAL_APPEARANCE_PROFILE).strip()

    @staticmethod
    def _appearance_render_settings(appearance_profile: str) -> dict[str, Any]:
        # All appearance aliases resolve to the single official renderer theme.
        return {"pdf_theme": "AXION Premium"}


    @staticmethod
    def _layout_render_settings(layout_strategy: LayoutStrategy | str) -> dict[str, Any]:
        strategy = _enum_value(LayoutStrategy, layout_strategy, LayoutStrategy.CURRENT_BEHAVIOR)
        mapping = {
            LayoutStrategy.CATEGORY_VEHICLE_PRODUCT_GRID: 3,
            LayoutStrategy.PRODUCT_GRID: 4,
            LayoutStrategy.PRODUCT_LIST: 1,
            LayoutStrategy.CARDS: 4,
        }
        return {"preview_columns": mapping[strategy]} if strategy in mapping else {}

    def load_from_workspace(self, workspace: Workspace) -> CompositionProfile:
        return self.select_profile(str(workspace.settings.get(self.WORKSPACE_PROFILE_KEY) or DEFAULT_PROFILE_ID))

    def preview_summary(self, workspace: Workspace | None = None) -> dict[str, Any]:
        profile = self.active_profile
        product_count = 0
        page_count = 0
        if workspace is not None:
            page_count = len(workspace.pages)
            product_count = sum(len(page.get("cards", [])) for page in workspace.pages)

        return {
            "profile_id": profile.id,
            "name": profile.name,
            "appearance": profile.appearance_profile,
            "layout": profile.layout_strategy.value,
            "category_image": profile.category_image_strategy.value,
            "product_image": profile.product_image_strategy.value,
            "prompt_profile": profile.prompt_profile.value,
            "visible_fields": [
                label
                for flag, label in (
                    ("show_category_image", "Imagem de categoria"),
                    ("show_category_description", "Descrição de categoria"),
                    ("show_category_banner", "Banner de categoria"),
                    ("show_product_image", "Imagem do produto"),
                    ("show_price", "Preço"),
                    ("show_code", "Código"),
                    ("show_brand", "Marca"),
                    ("show_application", "Aplicação"),
                    ("show_vehicle_on_category", "Veículo na categoria"),
                    ("show_vehicle_on_product", "Veículo no produto"),
                )
                if profile.policy.resolve(flag)
            ],
            "components": [
                {
                    "id": component.id,
                    "kind": component.kind.value,
                    "slot": component.slot.value,
                    "image_strategy": component.image_strategy.value,
                    "order": component.order,
                    "style": dict(component.style),
                }
                for component in profile.component_profile.visible_components()
            ],
            "page_count": page_count,
            "product_count": product_count,
        }

    def _replace_active(self, **changes: Any) -> CompositionProfile:
        self._active_profile = self.active_profile.with_updates(**changes)
        self.repository.save(self._active_profile)
        return self._active_profile

    def _load_or_default(self, profile_id: str) -> CompositionProfile:
        try:
            return self.repository.load(profile_id)
        except Exception:
            return self.repository.load(DEFAULT_PROFILE_ID)


def _enum_value(enum_type, raw_value: Any, default):
    if isinstance(raw_value, enum_type):
        return raw_value
    try:
        return enum_type(str(raw_value))
    except Exception:
        return default
