from axion.engines.theme_engine.design.registry import DESIGN_REGISTRY
from axion.engines.theme_engine.manifest import ThemeManifest
from axion.engines.theme_engine.themes.builtin import BUILTIN_THEME_MANIFESTS


def test_builtin_theme_manifests_are_valid():
    assert len(BUILTIN_THEME_MANIFESTS) >= 6
    for manifest in BUILTIN_THEME_MANIFESTS:
        assert isinstance(manifest, ThemeManifest)
        manifest.validate()


def test_registry_exposes_all_builtin_theme_names():
    names = DESIGN_REGISTRY.pdf_theme_names()
    assert "AXION Premium" in names
    assert "Classic Pro" in names
    assert "Corporate Blue" in names
    assert "Executive Dark" in names
    assert "Minimal Luxury" in names
    assert "Performance Red" in names
    assert "Catalog Magazine" in names
    assert DESIGN_REGISTRY.client_theme_names() == names


def test_legacy_aliases_resolve_to_supported_themes():
    assert DESIGN_REGISTRY.resolve_pdf_theme_name("current_behavior") == "AXION Premium"
    assert DESIGN_REGISTRY.resolve_pdf_theme_name("Dark") == "Executive Dark"
    assert DESIGN_REGISTRY.resolve_pdf_theme_name("Minimal") == "Minimal Luxury"
    assert DESIGN_REGISTRY.resolve_pdf_theme_name("Performance") == "Performance Red"
    assert DESIGN_REGISTRY.resolve_pdf_theme_name("Magazine") == "Catalog Magazine"


def test_layout_context_uses_selected_theme_without_touching_renderer():
    context = DESIGN_REGISTRY.layout_context(
        "Catálogo Teste",
        "Volkswagen",
        {
            "client_theme": "Corporate Blue",
            "pdf_theme": "Corporate Blue",
            "pdf_composition_runtime_enabled": True,
            "pdf_composition_layout_strategy": "product_grid",
            "preview_columns": 3,
        },
        3,
    )
    assert context.tokens.name == "Corporate Blue"
    assert context.tokens.primary == "#0057B8"
    assert context.cards.columns == 3
    assert context.style["name"] == "Corporate Blue"


def test_unknown_theme_falls_back_to_axion_premium():
    assert DESIGN_REGISTRY.resolve_pdf_theme_name("tema inexistente") == "AXION Premium"
    assert DESIGN_REGISTRY.get_client_theme("tema inexistente").name == "AXION Premium"
