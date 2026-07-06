from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import StrEnum
from types import MappingProxyType
from typing import Any, Mapping

from axion.domain.policies import BooleanPolicyMixin
from axion.domain.profiles import DataclassProfileMixin


class ImageStrategy(StrEnum):
    """Controls which visual source a catalog element should use."""

    CURRENT_BEHAVIOR = "current_behavior"
    VEHICLE_ONLY = "vehicle_only"
    PRODUCT_ONLY = "product_only"
    PRODUCT_WITH_VEHICLE = "product_with_vehicle"
    AI = "ai"
    NONE = "none"


class LayoutStrategy(StrEnum):
    """Controls catalog organization without changing the renderer in this stage."""

    CURRENT_BEHAVIOR = "current_behavior"
    CATEGORY_VEHICLE_PRODUCT_GRID = "category_vehicle_product_grid"
    PRODUCT_GRID = "product_grid"
    PRODUCT_LIST = "product_list"
    CARDS = "cards"


class PromptProfile(StrEnum):
    """Controls the prompt rules used by AI-assisted visual generation."""

    CURRENT_BEHAVIOR = "current_behavior"
    AUTO_PARTS_CLEAN_CATALOG = "auto_parts_clean_catalog"
    AGRICULTURAL = "agricultural"
    TRUCKS = "trucks"
    PREMIUM = "premium"
    CUSTOM = "custom"


class CatalogComponentKind(StrEnum):
    """Semantic catalog building blocks."""

    CATEGORY_TITLE = "category_title"
    CATEGORY_DESCRIPTION = "category_description"
    CATEGORY_IMAGE = "category_image"
    CATEGORY_BANNER = "category_banner"
    PRODUCT_CARD = "product_card"
    PRODUCT_IMAGE = "product_image"
    PRODUCT_TITLE = "product_title"
    PRODUCT_CODE = "product_code"
    PRODUCT_BRAND = "product_brand"
    PRODUCT_APPLICATION = "product_application"
    PRODUCT_PRICE = "product_price"
    FOOTER = "footer"
    PAGE_NUMBER = "page_number"
    WATERMARK = "watermark"


class CatalogComponentSlot(StrEnum):
    """Logical placement area for a component inside a catalog layout."""

    COVER = "cover"
    CATEGORY_HEADER = "category_header"
    CATEGORY_MEDIA = "category_media"
    CATEGORY_BODY = "category_body"
    PRODUCT_GRID = "product_grid"
    PRODUCT_CARD_HEADER = "product_card_header"
    PRODUCT_CARD_MEDIA = "product_card_media"
    PRODUCT_CARD_BODY = "product_card_body"
    PRODUCT_CARD_FOOTER = "product_card_footer"
    PAGE_FOOTER = "page_footer"
    BACKGROUND = "background"


@dataclass(frozen=True, slots=True)
class CatalogComponentSpec:
    """Declarative specification for one catalog component.

    The same semantic component can move between slots per customer profile.
    Example: a vehicle image can live in the category header for one customer
    and in the product media area for another customer without creating a new
    renderer branch.
    """

    id: str
    kind: CatalogComponentKind
    slot: CatalogComponentSlot
    visible: bool = True
    order: int = 0
    image_strategy: ImageStrategy = ImageStrategy.CURRENT_BEHAVIOR
    style: Mapping[str, Any] = field(default_factory=dict)
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        normalized_id = (self.id or "").strip()
        if not normalized_id:
            raise ValueError("CatalogComponentSpec.id is required")
        object.__setattr__(self, "id", normalized_id)
        object.__setattr__(self, "style", MappingProxyType(dict(self.style)))
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))

    def with_updates(self, **changes: Any) -> "CatalogComponentSpec":
        allowed = {field.name for field in self.__dataclass_fields__.values()}
        safe_changes = {key: value for key, value in changes.items() if key in allowed}
        return replace(self, **safe_changes)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind.value,
            "slot": self.slot.value,
            "visible": self.visible,
            "order": self.order,
            "image_strategy": self.image_strategy.value,
            "style": dict(self.style),
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "CatalogComponentSpec":
        payload = dict(data or {})
        return cls(
            id=str(payload.get("id") or "").strip(),
            kind=_enum_value(CatalogComponentKind, payload.get("kind"), CatalogComponentKind.PRODUCT_CARD),
            slot=_enum_value(CatalogComponentSlot, payload.get("slot"), CatalogComponentSlot.PRODUCT_GRID),
            visible=bool(payload.get("visible", True)),
            order=int(payload.get("order") or 0),
            image_strategy=_enum_value(ImageStrategy, payload.get("image_strategy"), ImageStrategy.CURRENT_BEHAVIOR),
            style=dict(payload.get("style") or {}),
            metadata=dict(payload.get("metadata") or {}),
        )


@dataclass(frozen=True, slots=True)
class CatalogComponentProfile:
    """Reusable component arrangement for a composition profile."""

    components: tuple[CatalogComponentSpec, ...] = field(default_factory=tuple)
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        normalized: list[CatalogComponentSpec] = []
        for component in self.components:
            if isinstance(component, CatalogComponentSpec):
                normalized.append(component)
            else:
                normalized.append(CatalogComponentSpec.from_dict(component))
        normalized.sort(key=lambda item: (item.slot.value, item.order, item.id))
        object.__setattr__(self, "components", tuple(normalized))
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))

    def visible_components(self) -> tuple[CatalogComponentSpec, ...]:
        return tuple(component for component in self.components if component.visible)

    def components_for_slot(self, slot: CatalogComponentSlot | str) -> tuple[CatalogComponentSpec, ...]:
        selected_slot = _enum_value(CatalogComponentSlot, slot, CatalogComponentSlot.PRODUCT_GRID)
        return tuple(
            component
            for component in self.components
            if component.visible and component.slot == selected_slot
        )

    def component(self, component_id: str) -> CatalogComponentSpec | None:
        selected_id = (component_id or "").strip()
        for component in self.components:
            if component.id == selected_id:
                return component
        return None

    def image_strategy_for(self, kind: CatalogComponentKind | str, default: ImageStrategy = ImageStrategy.CURRENT_BEHAVIOR) -> ImageStrategy:
        selected_kind = _enum_value(CatalogComponentKind, kind, None)
        if selected_kind is None:
            return default
        for component in self.components:
            if component.kind == selected_kind and component.visible:
                return component.image_strategy
        return default

    def with_component(self, updated_component: CatalogComponentSpec) -> "CatalogComponentProfile":
        components = [component for component in self.components if component.id != updated_component.id]
        components.append(updated_component)
        return CatalogComponentProfile(tuple(components), metadata=dict(self.metadata))

    def without_component(self, component_id: str) -> "CatalogComponentProfile":
        selected_id = (component_id or "").strip()
        return CatalogComponentProfile(
            tuple(component for component in self.components if component.id != selected_id),
            metadata=dict(self.metadata),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "components": [component.to_dict() for component in self.components],
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> "CatalogComponentProfile":
        payload = dict(data or {})
        components = tuple(CatalogComponentSpec.from_dict(item) for item in payload.get("components") or ())
        return cls(components=components, metadata=dict(payload.get("metadata") or {}))


def default_component_profile() -> CatalogComponentProfile:
    """Component arrangement that preserves the current catalog behavior."""

    return CatalogComponentProfile(
        components=(
            CatalogComponentSpec(
                id="category_title",
                kind=CatalogComponentKind.CATEGORY_TITLE,
                slot=CatalogComponentSlot.CATEGORY_HEADER,
                order=10,
                image_strategy=ImageStrategy.NONE,
            ),
            CatalogComponentSpec(
                id="category_image",
                kind=CatalogComponentKind.CATEGORY_IMAGE,
                slot=CatalogComponentSlot.CATEGORY_MEDIA,
                visible=False,
                order=20,
                image_strategy=ImageStrategy.CURRENT_BEHAVIOR,
            ),
            CatalogComponentSpec(
                id="product_card",
                kind=CatalogComponentKind.PRODUCT_CARD,
                slot=CatalogComponentSlot.PRODUCT_GRID,
                order=10,
                image_strategy=ImageStrategy.NONE,
            ),
            CatalogComponentSpec(
                id="product_image",
                kind=CatalogComponentKind.PRODUCT_IMAGE,
                slot=CatalogComponentSlot.PRODUCT_CARD_MEDIA,
                order=20,
                image_strategy=ImageStrategy.CURRENT_BEHAVIOR,
            ),
            CatalogComponentSpec(
                id="product_title",
                kind=CatalogComponentKind.PRODUCT_TITLE,
                slot=CatalogComponentSlot.PRODUCT_CARD_BODY,
                order=30,
                image_strategy=ImageStrategy.NONE,
            ),
            CatalogComponentSpec(
                id="product_code",
                kind=CatalogComponentKind.PRODUCT_CODE,
                slot=CatalogComponentSlot.PRODUCT_CARD_BODY,
                order=40,
                image_strategy=ImageStrategy.NONE,
            ),
            CatalogComponentSpec(
                id="product_brand",
                kind=CatalogComponentKind.PRODUCT_BRAND,
                slot=CatalogComponentSlot.PRODUCT_CARD_BODY,
                order=50,
                image_strategy=ImageStrategy.NONE,
            ),
            CatalogComponentSpec(
                id="product_application",
                kind=CatalogComponentKind.PRODUCT_APPLICATION,
                slot=CatalogComponentSlot.PRODUCT_CARD_BODY,
                order=60,
                image_strategy=ImageStrategy.NONE,
            ),
            CatalogComponentSpec(
                id="product_price",
                kind=CatalogComponentKind.PRODUCT_PRICE,
                slot=CatalogComponentSlot.PRODUCT_CARD_FOOTER,
                order=70,
                image_strategy=ImageStrategy.NONE,
            ),
        ),
        metadata={"compatibility": "preserve_current_visual_result"},
    )


def auto_parts_category_vehicle_component_profile() -> CatalogComponentProfile:
    """Current customer arrangement: vehicle image in category/title area, product-only items."""

    profile = default_component_profile()
    category_image = profile.component("category_image")
    product_image = profile.component("product_image")
    if category_image is None or product_image is None:
        return profile
    return (
        profile
        .with_component(
            category_image.with_updates(
                visible=True,
                slot=CatalogComponentSlot.CATEGORY_HEADER,
                image_strategy=ImageStrategy.VEHICLE_ONLY,
                style={"placement": "title_visual", "fit": "cover"},
            )
        )
        .with_component(
            product_image.with_updates(
                image_strategy=ImageStrategy.PRODUCT_ONLY,
                style={"placement": "product_media", "fit": "contain"},
            )
        )
    )


def product_vehicle_component_profile() -> CatalogComponentProfile:
    """Alternative customer arrangement: vehicle is shown with each product."""

    profile = default_component_profile()
    product_image = profile.component("product_image")
    if product_image is None:
        return profile
    return profile.with_component(
        product_image.with_updates(
            image_strategy=ImageStrategy.PRODUCT_WITH_VEHICLE,
            style={"placement": "product_media", "fit": "contain"},
        )
    )


@dataclass(frozen=True, slots=True)
class CatalogPolicy(BooleanPolicyMixin):
    """Business-display decisions for a catalog composition.

    Policy is intentionally separated from visual theme and layout. It answers
    yes/no decisions such as whether to show prices, codes, vehicle images or
    category images.
    """

    show_category_image: bool = False
    show_category_description: bool = False
    show_category_banner: bool = False
    show_product_image: bool = True
    show_vehicle_on_category: bool = False
    show_vehicle_on_product: bool = False
    show_price: bool = True
    show_code: bool = True
    show_brand: bool = True
    show_application: bool = True
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))

    def to_dict(self) -> dict[str, Any]:
        return {
            "show_category_image": self.show_category_image,
            "show_category_description": self.show_category_description,
            "show_category_banner": self.show_category_banner,
            "show_product_image": self.show_product_image,
            "show_vehicle_on_category": self.show_vehicle_on_category,
            "show_vehicle_on_product": self.show_vehicle_on_product,
            "show_price": self.show_price,
            "show_code": self.show_code,
            "show_brand": self.show_brand,
            "show_application": self.show_application,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> "CatalogPolicy":
        payload = dict(data or {})
        known = {field.name for field in cls.__dataclass_fields__.values()}
        return cls(**{key: value for key, value in payload.items() if key in known})


@dataclass(frozen=True, slots=True)
class CompositionProfile(DataclassProfileMixin):
    """Composable profile for the PDF Generator Module.

    A profile combines policy decisions and strategy selections. It does not
    contain customer-specific hardcoded logic and can be selected by id.
    """

    id: str
    name: str
    policy: CatalogPolicy = field(default_factory=CatalogPolicy)
    category_image_strategy: ImageStrategy = ImageStrategy.CURRENT_BEHAVIOR
    product_image_strategy: ImageStrategy = ImageStrategy.CURRENT_BEHAVIOR
    layout_strategy: LayoutStrategy = LayoutStrategy.CURRENT_BEHAVIOR
    prompt_profile: PromptProfile = PromptProfile.CURRENT_BEHAVIOR
    appearance_profile: str = "current_behavior"
    description: str = ""
    component_profile: CatalogComponentProfile = field(default_factory=default_component_profile)
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        normalized_id = (self.id or "").strip()
        normalized_name = (self.name or "").strip()
        if not normalized_id:
            raise ValueError("CompositionProfile.id is required")
        if not normalized_name:
            raise ValueError("CompositionProfile.name is required")
        if not isinstance(self.component_profile, CatalogComponentProfile):
            object.__setattr__(self, "component_profile", CatalogComponentProfile.from_dict(self.component_profile))
        object.__setattr__(self, "id", normalized_id)
        object.__setattr__(self, "name", normalized_name)
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))

    def strategy_for(self, element: str) -> ImageStrategy:
        """Return the image strategy for a catalog element.

        Supported elements are "category" and "product". Unknown elements fall
        back to ImageStrategy.NONE to avoid accidental rendering assumptions.
        """

        normalized = (element or "").strip().lower()
        if normalized == "category":
            return self.category_image_strategy
        if normalized == "product":
            return self.product_image_strategy
        return ImageStrategy.NONE

    def component_strategy_for(self, component_kind: CatalogComponentKind | str, default: ImageStrategy = ImageStrategy.CURRENT_BEHAVIOR) -> ImageStrategy:
        """Return the image strategy configured for a semantic catalog component."""

        return self.component_profile.image_strategy_for(component_kind, default)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": "AXION_COMPOSITION_PROFILE",
            "schema_version": 2,
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "appearance_profile": self.appearance_profile,
            "policy": self.policy.to_dict(),
            "category_image_strategy": self.category_image_strategy.value,
            "product_image_strategy": self.product_image_strategy.value,
            "layout_strategy": self.layout_strategy.value,
            "prompt_profile": self.prompt_profile.value,
            "component_profile": self.component_profile.to_dict(),
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "CompositionProfile":
        payload = dict(data or {})
        return cls(
            id=str(payload.get("id") or "").strip(),
            name=str(payload.get("name") or "").strip(),
            description=str(payload.get("description") or ""),
            appearance_profile=str(payload.get("appearance_profile") or "current_behavior"),
            policy=CatalogPolicy.from_dict(payload.get("policy")),
            category_image_strategy=_enum_value(
                ImageStrategy,
                payload.get("category_image_strategy"),
                ImageStrategy.CURRENT_BEHAVIOR,
            ),
            product_image_strategy=_enum_value(
                ImageStrategy,
                payload.get("product_image_strategy"),
                ImageStrategy.CURRENT_BEHAVIOR,
            ),
            layout_strategy=_enum_value(
                LayoutStrategy,
                payload.get("layout_strategy"),
                LayoutStrategy.CURRENT_BEHAVIOR,
            ),
            prompt_profile=_enum_value(
                PromptProfile,
                payload.get("prompt_profile"),
                PromptProfile.CURRENT_BEHAVIOR,
            ),
            component_profile=CatalogComponentProfile.from_dict(payload.get("component_profile")),
            metadata=dict(payload.get("metadata") or {}),
        )


def _enum_value(enum_type, raw_value: Any, default):
    try:
        return enum_type(str(raw_value))
    except Exception:
        return default
