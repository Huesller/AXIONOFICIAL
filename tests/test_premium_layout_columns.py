from __future__ import annotations

from axion.core.project.project import Project
from axion.core.workspace.workspace import Workspace
from axion.engines.render_engine.pdf.builders.catalog_pdf_builder import CatalogPdfBuilder
from axion.engines.render_engine.pdf.engine.pdf_engine import PdfEngine
from axion.engines.theme_engine.design.registry import DESIGN_REGISTRY


def _workspace(columns: int) -> Workspace:
    cards = [
        {
            "automaker": "BMW",
            "vehicle": "Serie 3 (E90)",
            "category": "Farol",
            "description": f"Farol dianteiro premium {index}",
            "code": f"AX{columns}{index:03d}",
            "manufacturer_code": f"OEM{index:03d}",
            "brand": "AXION",
        }
        for index in range(1, 13)
    ]
    return Workspace(
        project=Project(name="AXION TESTE", client_name="AXION"),
        pages=[{"name": "Pagina 1", "cards": cards}],
        settings={
            "pdf_theme": "AXION Premium",
            "preview_columns": columns,
            "pdf_include_cover": False,
            "pdf_include_index": False,
            "pdf_composition_runtime_enabled": True,
            "pdf_composition_layout_strategy": "category_vehicle_product_grid",
            "pdf_show_vehicle_on_category": True,
            "pdf_show_product_image": True,
            "pdf_show_code": True,
            "pdf_show_brand": True,
            "pdf_show_application": True,
            "pdf_show_manufacturer_code": True,
        },
    )


def test_premium_renderer_supports_two_to_six_columns() -> None:
    builder = CatalogPdfBuilder()
    engine = PdfEngine()

    for columns in range(2, 7):
        workspace = _workspace(columns)
        document = builder.build_from_workspace(workspace)
        context = DESIGN_REGISTRY.layout_context(
            document.title,
            document.pages[0].title,
            document.settings,
            document.columns,
        )

        assert document.columns == columns
        assert context.cards.columns == columns
        assert context.cards.card_height > 0
        assert context.cards.gap_x > 0

        preview = engine.render_preview_page(document, 0)
        assert preview.size == context.page.size


def test_catalog_builder_clamps_grid_columns_to_six() -> None:
    document = CatalogPdfBuilder().build_from_workspace(_workspace(8))
    assert document.columns == 6
