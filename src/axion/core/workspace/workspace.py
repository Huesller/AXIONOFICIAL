from __future__ import annotations

from dataclasses import dataclass, field

from axion.core.project.project import Project
from axion.engines.theme_engine.design.registry import DESIGN_REGISTRY
from axion.engines.theme_engine.themes.theme import Theme


@dataclass(slots=True)
class Workspace:
    project: Project
    theme: Theme = field(default_factory=Theme)
    pages: list[dict] = field(default_factory=lambda: [{"name": "Página 1", "cards": []}])
    assets: list[dict] = field(default_factory=list)
    settings: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "format": "AXION_WORKSPACE",
            "schema_version": "10.0",
            "project": self.project.to_dict(),
            "theme": self.theme.to_dict(),
            "pages": self.pages,
            "assets": self.assets,
            "settings": self.settings,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Workspace":
        theme = Theme.from_dict(data.get("theme", {}))
        settings = dict(data.get("settings", {}))
        settings.pop("preview_pdf_real", None)
        settings.pop("preview_scope", None)
        settings["client_theme"] = DESIGN_REGISTRY.get_client_theme(
            settings.get("client_theme") or theme.name
        ).name
        settings.setdefault("client_primary_color", theme.primary_color)
        settings.setdefault("client_secondary_color", theme.background_color)
        project_data = data.get("project", {})
        default_client = project_data.get("client_name") or project_data.get("name") or "Cliente"
        settings.setdefault("client_name", default_client)
        settings.setdefault("pdf_header_left", default_client)
        settings.setdefault("pdf_header_center", "")
        settings.setdefault("pdf_header_right", "{year}")
        settings.setdefault("pdf_footer_left", "")
        settings.setdefault("pdf_footer_center", "")
        settings.setdefault("pdf_footer_right", "{page} / {total_pages}")
        settings["pdf_theme"] = DESIGN_REGISTRY.resolve_pdf_theme_name(settings.get("pdf_theme"))
        settings.setdefault("preview_columns", 4)
        settings.setdefault("catalog_card_density", "comfortable")
        settings.setdefault("pdf_show_client_logo", True)
        settings.setdefault("pdf_show_manufacturer_code", True)
        settings.setdefault("cover_support_text", "Catalogo comercial organizado a partir dos dados do projeto.")
        settings.setdefault("cover_year", "")
        settings.setdefault("cover_highlight_1", "Organizacao clara")
        settings.setdefault("cover_highlight_2", "Consulta objetiva")
        settings.setdefault("cover_highlight_3", "Apresentacao premium")
        return cls(
            project=Project.from_dict(data["project"]),
            theme=theme,
            pages=data.get("pages", [{"name": "Página 1", "cards": []}]),
            assets=data.get("assets", []),
            settings=settings,
        )
