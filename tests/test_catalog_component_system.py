from axion.services.pdf.composition import (
    CURRENT_CLIENT_PROFILE_ID,
    CatalogComponentKind,
    CatalogComponentSlot,
    CatalogComponentSpec,
    ImageStrategy,
    build_default_registry,
    product_vehicle_component_profile,
)
from axion.services.pdf.composition.models import CompositionProfile


def test_default_profile_exposes_component_profile_without_changing_legacy_strategies():
    profile = build_default_registry().get()

    assert profile.strategy_for("category") == ImageStrategy.CURRENT_BEHAVIOR
    assert profile.strategy_for("product") == ImageStrategy.CURRENT_BEHAVIOR
    assert profile.component_strategy_for(CatalogComponentKind.PRODUCT_IMAGE) == ImageStrategy.CURRENT_BEHAVIOR
    assert profile.component_profile.component("category_title") is not None


def test_current_client_profile_separates_vehicle_title_area_from_product_image():
    profile = build_default_registry().get(CURRENT_CLIENT_PROFILE_ID)

    category_components = profile.component_profile.components_for_slot(CatalogComponentSlot.CATEGORY_HEADER)
    product_media = profile.component_profile.components_for_slot(CatalogComponentSlot.PRODUCT_CARD_MEDIA)

    category_image = next(component for component in category_components if component.kind == CatalogComponentKind.CATEGORY_IMAGE)
    product_image = next(component for component in product_media if component.kind == CatalogComponentKind.PRODUCT_IMAGE)

    assert category_image.image_strategy == ImageStrategy.VEHICLE_ONLY
    assert category_image.style["placement"] == "title_visual"
    assert product_image.image_strategy == ImageStrategy.PRODUCT_ONLY
    assert product_image.style["placement"] == "product_media"


def test_alternative_customer_can_place_vehicle_with_each_product():
    component_profile = product_vehicle_component_profile()

    assert component_profile.image_strategy_for(CatalogComponentKind.PRODUCT_IMAGE) == ImageStrategy.PRODUCT_WITH_VEHICLE


def test_component_profile_roundtrip_keeps_slots_strategies_and_style():
    profile = build_default_registry().get(CURRENT_CLIENT_PROFILE_ID)
    restored = CompositionProfile.from_dict(profile.to_dict())

    restored_category = restored.component_profile.component("category_image")
    restored_product = restored.component_profile.component("product_image")

    assert restored_category is not None
    assert restored_category.slot == CatalogComponentSlot.CATEGORY_HEADER
    assert restored_category.image_strategy == ImageStrategy.VEHICLE_ONLY
    assert restored_category.style["placement"] == "title_visual"
    assert restored_product is not None
    assert restored_product.image_strategy == ImageStrategy.PRODUCT_ONLY


def test_component_profile_can_move_same_component_without_new_layout():
    profile = build_default_registry().get(CURRENT_CLIENT_PROFILE_ID)
    category_image = profile.component_profile.component("category_image")
    moved = category_image.with_updates(
        slot=CatalogComponentSlot.PRODUCT_CARD_MEDIA,
        image_strategy=ImageStrategy.PRODUCT_WITH_VEHICLE,
        style={"placement": "product_media"},
    )

    updated = profile.component_profile.with_component(moved)

    assert not any(
        component.kind == CatalogComponentKind.CATEGORY_IMAGE
        for component in updated.components_for_slot(CatalogComponentSlot.CATEGORY_HEADER)
    )
    assert any(
        component.kind == CatalogComponentKind.CATEGORY_IMAGE
        and component.image_strategy == ImageStrategy.PRODUCT_WITH_VEHICLE
        for component in updated.components_for_slot(CatalogComponentSlot.PRODUCT_CARD_MEDIA)
    )


def test_component_spec_rejects_empty_id():
    try:
        CatalogComponentSpec(
            id="",
            kind=CatalogComponentKind.PRODUCT_IMAGE,
            slot=CatalogComponentSlot.PRODUCT_CARD_MEDIA,
        )
    except ValueError as exc:
        assert "id is required" in str(exc)
    else:
        raise AssertionError("CatalogComponentSpec should reject empty ids")
