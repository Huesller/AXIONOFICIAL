from __future__ import annotations

from pathlib import Path


def test_live_composer_applies_renderer_runtime_settings_to_workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("AXION_DATA_DIR", str(tmp_path / "AXION_DATA"))

    from axion.services.pdf.composition import ImageStrategy, LayoutStrategy, LiveCatalogComposer

    class Workspace:
        def __init__(self):
            self.settings = {}
            self.pages = []
            self.project = type("Project", (), {"name": "Teste"})()

    workspace = Workspace()
    composer = LiveCatalogComposer()
    composer.update_appearance("industrial")
    composer.update_layout(LayoutStrategy.PRODUCT_LIST)
    composer.update_product_image(ImageStrategy.NONE)
    composer.update_policy(
        show_product_image=False,
        show_code=False,
        show_brand=False,
        show_application=True,
        show_price=True,
        show_vehicle_on_category=False,
    )

    composer.apply_to_workspace(workspace)

    assert workspace.settings["pdf_composition_runtime_enabled"] is True
    assert workspace.settings["pdf_composition_profile_id"] == composer.active_profile.id
    assert workspace.settings["pdf_composition_profile_snapshot"]["id"] == composer.active_profile.id
    assert workspace.settings["pdf_theme"] == "AXION Premium"
    assert workspace.settings["preview_columns"] == 1
    assert workspace.settings["pdf_show_product_image"] is False
    assert workspace.settings["pdf_show_code"] is False
    assert workspace.settings["pdf_show_brand"] is False
    assert workspace.settings["pdf_show_vehicle_on_category"] is False


def test_pdf_service_restores_runtime_settings_from_profile_id(tmp_path, monkeypatch):
    monkeypatch.setenv("AXION_DATA_DIR", str(tmp_path / "AXION_DATA"))

    from axion.services.pdf.composition import CURRENT_CLIENT_PROFILE_ID, LiveCatalogComposer
    from axion.services.pdf.pdf_service import PdfService

    class FakeBuilder:
        def build_from_workspace(self, workspace):
            return dict(workspace.settings)

    class Workspace:
        def __init__(self):
            self.settings = {LiveCatalogComposer.WORKSPACE_PROFILE_KEY: CURRENT_CLIENT_PROFILE_ID}
            self.pages = []
            self.project = type("Project", (), {"name": "Teste"})()

    workspace = Workspace()
    service = PdfService(builder=FakeBuilder())

    settings_snapshot = service.build_document(workspace)

    assert settings_snapshot["pdf_composition_runtime_enabled"] is True
    assert settings_snapshot["pdf_composition_profile_id"] == CURRENT_CLIENT_PROFILE_ID
    assert "pdf_composition_profile_snapshot" in settings_snapshot


def test_catalog_layout_consumes_composition_runtime_flags():
    source = Path("src/axion/engines/render_engine/pdf/layouts/catalog_pages.py").read_text(encoding="utf-8")

    assert "def _composition_flag" in source
    assert "pdf_show_product_image" in source
    assert "pdf_show_code" in source
    assert "pdf_show_brand" in source
    assert "pdf_show_application" in source
    assert "pdf_show_category_banner" in source
    assert "draw_category_composition_header" in source
