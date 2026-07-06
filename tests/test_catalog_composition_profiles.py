from __future__ import annotations


def test_default_composition_profile_loads_and_preserves_current_behavior():
    from axion.services.pdf.composition import DEFAULT_PROFILE_ID, ImageStrategy, build_default_registry

    registry = build_default_registry()
    profile = registry.get(DEFAULT_PROFILE_ID)

    assert profile.id == DEFAULT_PROFILE_ID
    assert profile.category_image_strategy == ImageStrategy.CURRENT_BEHAVIOR
    assert profile.product_image_strategy == ImageStrategy.CURRENT_BEHAVIOR
    assert profile.policy.resolve("show_product_image") is True
    assert profile.policy.resolve("show_vehicle_on_category") is False


def test_catalog_policy_resolves_flags_with_safe_unknown_fallback():
    from axion.services.pdf.composition import CatalogPolicy

    policy = CatalogPolicy(show_price=False, show_code=True)

    assert policy.resolve("show_price", default=True) is False
    assert policy.resolve("show_code") is True
    assert policy.resolve("unknown_future_flag", default=True) is True
    assert policy.resolve("unknown_future_flag", default=False) is False


def test_current_client_profile_selects_strategies_without_customer_hardcode():
    from axion.services.pdf.composition import (
        CURRENT_CLIENT_PROFILE_ID,
        ImageStrategy,
        LayoutStrategy,
        PromptProfile,
        build_default_registry,
    )

    registry = build_default_registry()
    profile = registry.get(CURRENT_CLIENT_PROFILE_ID)

    assert profile.strategy_for("category") == ImageStrategy.VEHICLE_ONLY
    assert profile.strategy_for("product") == ImageStrategy.PRODUCT_ONLY
    assert profile.strategy_for("unknown") == ImageStrategy.NONE
    assert profile.layout_strategy == LayoutStrategy.CATEGORY_VEHICLE_PRODUCT_GRID
    assert profile.prompt_profile == PromptProfile.AUTO_PARTS_CLEAN_CATALOG
    assert profile.policy.resolve("show_vehicle_on_category") is True
    assert profile.policy.resolve("show_vehicle_on_product") is False


def test_missing_composition_profile_falls_back_to_default_behavior():
    from axion.services.pdf.composition import DEFAULT_PROFILE_ID, build_default_registry

    registry = build_default_registry()

    missing = registry.get("nonexistent-profile")
    default = registry.get(DEFAULT_PROFILE_ID)

    assert missing is default
    assert missing.id == DEFAULT_PROFILE_ID


def test_pdf_service_exposes_composition_profile_resolution():
    from axion.services.pdf import CURRENT_CLIENT_PROFILE_ID, DEFAULT_PROFILE_ID, PdfService

    service = PdfService()

    assert service.resolve_composition_profile().id == DEFAULT_PROFILE_ID
    assert service.resolve_composition_profile(CURRENT_CLIENT_PROFILE_ID).id == CURRENT_CLIENT_PROFILE_ID
    assert service.resolve_composition_profile("missing").id == DEFAULT_PROFILE_ID
