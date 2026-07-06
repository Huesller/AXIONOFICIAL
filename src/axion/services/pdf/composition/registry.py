from __future__ import annotations

from collections.abc import Iterable

from axion.services.pdf.composition.models import (
    CatalogPolicy,
    CompositionProfile,
    ImageStrategy,
    LayoutStrategy,
    PromptProfile,
    auto_parts_category_vehicle_component_profile,
    default_component_profile,
)

DEFAULT_PROFILE_ID = "default_current_behavior"
CURRENT_CLIENT_PROFILE_ID = "auto_parts_category_vehicle_product_only"


class CatalogCompositionProfileRegistry:
    """In-memory registry for PDF composition profiles.

    This foundation intentionally stays small: profiles are registered by id,
    selected without customer hardcoding, and missing ids safely fall back to the
    default behavior-preserving profile.
    """

    def __init__(
        self,
        profiles: Iterable[CompositionProfile] | None = None,
        default_profile_id: str = DEFAULT_PROFILE_ID,
    ) -> None:
        self.default_profile_id = default_profile_id
        self._profiles: dict[str, CompositionProfile] = {}
        for profile in profiles or ():
            self.register(profile)

    def register(self, profile: CompositionProfile) -> None:
        if not profile.id or not profile.id.strip():
            raise ValueError("CompositionProfile.id is required")
        self._profiles[profile.id] = profile

    def get(self, profile_id: str | None = None) -> CompositionProfile:
        selected_id = (profile_id or self.default_profile_id).strip() or self.default_profile_id
        profile = self._profiles.get(selected_id)
        if profile is not None:
            return profile

        fallback = self._profiles.get(self.default_profile_id)
        if fallback is None:
            raise LookupError(f"Default composition profile not registered: {self.default_profile_id}")
        return fallback

    def has(self, profile_id: str) -> bool:
        return profile_id in self._profiles

    def all(self) -> tuple[CompositionProfile, ...]:
        return tuple(self._profiles.values())


def default_current_behavior_profile() -> CompositionProfile:
    """Profile that preserves the current PDF behavior."""

    return CompositionProfile(
        id=DEFAULT_PROFILE_ID,
        name="Default current behavior",
        description="Preserves current catalog behavior while enabling profile selection.",
        policy=CatalogPolicy(
            show_category_image=False,
            show_product_image=True,
            show_vehicle_on_category=False,
            show_vehicle_on_product=False,
            show_price=True,
            show_code=True,
            show_brand=True,
            show_application=True,
            metadata={"compatibility": "preserve_current_visual_result"},
        ),
        category_image_strategy=ImageStrategy.CURRENT_BEHAVIOR,
        product_image_strategy=ImageStrategy.CURRENT_BEHAVIOR,
        layout_strategy=LayoutStrategy.CURRENT_BEHAVIOR,
        prompt_profile=PromptProfile.CURRENT_BEHAVIOR,
        component_profile=default_component_profile(),
    )


def current_client_auto_parts_profile() -> CompositionProfile:
    """Profile for the current client need without hardcoding the client."""

    return CompositionProfile(
        id=CURRENT_CLIENT_PROFILE_ID,
        name="Auto parts: category vehicle, product only",
        description=(
            "Categories use vehicle images; products use product-only images. "
            "This models the current client's catalog organization as reusable composition."
        ),
        policy=CatalogPolicy(
            show_category_image=True,
            show_product_image=True,
            show_vehicle_on_category=True,
            show_vehicle_on_product=False,
            show_price=True,
            show_code=True,
            show_brand=True,
            show_application=True,
            metadata={"market": "auto_parts"},
        ),
        category_image_strategy=ImageStrategy.VEHICLE_ONLY,
        product_image_strategy=ImageStrategy.PRODUCT_ONLY,
        layout_strategy=LayoutStrategy.CATEGORY_VEHICLE_PRODUCT_GRID,
        prompt_profile=PromptProfile.AUTO_PARTS_CLEAN_CATALOG,
        component_profile=auto_parts_category_vehicle_component_profile(),
    )


def build_default_registry() -> CatalogCompositionProfileRegistry:
    registry = CatalogCompositionProfileRegistry(default_profile_id=DEFAULT_PROFILE_ID)
    registry.register(default_current_behavior_profile())
    registry.register(current_client_auto_parts_profile())
    return registry
