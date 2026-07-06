from __future__ import annotations

from pathlib import Path

from axion.core.workspace.workspace import Workspace
from axion.core.intelligence import SuggestionEngine, SuggestionReportWriter
from axion.services.catalog.catalog_service import CatalogService
from axion.services.catalog.catalog_diagnostics import CatalogDiagnostics
from axion.services.imports.import_service import ImportService
from axion.services.observation import ObservationEngine
from axion.services.pdf.pdf_service import PdfService
from axion.services.projects.project_service import ProjectService
from axion.application.bootstrap import register_default_providers
from axion.application.container import CONTAINER, AxionContainer
from axion.utils.logger import get_logger


class MainController:
    """Controller principal do desktop.

    Mantém fluxo de aplicação fora das telas. A UI apenas dispara ações.
    """

    def __init__(self, container: AxionContainer = CONTAINER) -> None:
        register_default_providers(container)
        self.container = container
        self.logger = get_logger("axion.controller")
        self.projects = container.resolve("project_service")
        self.catalog = container.resolve("catalog_service")
        self.diagnostics = container.resolve("catalog_diagnostics")
        self.observation = container.resolve("observation_engine")
        self.suggestions = container.resolve("suggestion_engine")
        self.suggestion_reports = container.resolve("suggestion_report_writer")
        self.imports = container.resolve("import_service")
        self.pdf = container.resolve("pdf_service")

    def recent_projects(self) -> list[dict]:
        return self.projects.recent_projects()

    def create_empty_project(self, name: str, client_name: str) -> tuple[Workspace, Path]:
        self.logger.info("Creating project: %s", name)
        return self.projects.create_project(name=name, client_name=client_name)

    def open_project(self, path: str | Path) -> tuple[Workspace, Path]:
        self.logger.info("Opening project: %s", path)
        return self.projects.open_project(path)

    def save_workspace(self, workspace: Workspace, path: Path) -> None:
        self.projects.save_project(workspace, path)

    def delete_project(self, path: str | Path) -> None:
        self.projects.delete_project(path)

    def create_catalog_from_excel(self, excel_path: Path, project_name: str, client_name: str = "AXION") -> tuple[Workspace, Path, int]:
        workspace, project_path = self.projects.create_project(project_name, client_name=client_name, category="Catalog")
        products = self.imports.import_excel(excel_path)
        workspace = self.catalog.replace_products_and_generate(workspace, products)
        self.projects.save_project(workspace, project_path)
        return workspace, project_path, len(products)

    def preview_import_source(self, source_path: Path, existing_db_path: Path | None = None):
        return self.imports.preview_source(source_path, existing_db_path)

    def create_catalog_from_client_package(self, package_path: Path, project_name: str) -> tuple[Workspace, Path, object]:
        workspace, project_path = self.projects.create_project(project_name, client_name="Cliente", category="Catalog")
        products, metadata = self.imports.import_source(package_path, project_path.parent)
        workspace, stats = self.catalog.upsert_products_and_generate(workspace, products)
        workspace.settings.update({
            "client_package_imported": True,
            "last_import_source": str(package_path),
            **metadata,
            "last_import_stats": stats,
        })
        self.projects.save_project(workspace, project_path)
        return workspace, project_path, {"products": products, "stats": stats, **metadata}

    def update_catalog_from_source(self, workspace: Workspace, project_path: Path, source_path: Path) -> tuple[Workspace, dict]:
        products, metadata = self.imports.import_source(source_path, project_path.parent)
        workspace, stats = self.catalog.upsert_products_and_generate(workspace, products)
        workspace.settings.update({
            "last_import_source": str(source_path),
            **metadata,
            "last_import_stats": stats,
        })
        self.projects.save_project(workspace, project_path)
        return workspace, {"products": products, "stats": stats, **metadata}

    def export_catalog_pdf(self, workspace: Workspace, project_path: Path, output_path: Path | None = None) -> Path:
        self.logger.info("Exporting catalog PDF: %s", project_path)
        self.projects.save_project(workspace, project_path)
        return self.pdf.export_catalog_pdf(workspace, project_path, output_path)

    def export_catalog_diagnostics(self, workspace: Workspace, project_path: Path, output_path: Path | None = None) -> Path:
        self.logger.info("Exporting catalog diagnostics: %s", project_path)
        self.projects.save_project(workspace, project_path)
        if output_path is None:
            safe_name = "".join(ch if ch.isalnum() or ch in "-_ " else "_" for ch in workspace.project.name).strip() or "catalogo"
            output_path = project_path.parent / "exports" / f"{safe_name}_diagnostico.txt"
        return self.diagnostics.write_report(workspace, output_path)

    def catalog_diagnostics_summary(self, workspace: Workspace) -> str:
        return self.diagnostics.summary_text(workspace)

    def export_observation_report(self, workspace: Workspace, project_path: Path, output_path: Path | None = None) -> Path:
        self.logger.info("Exporting organization observation report: %s", project_path)
        if output_path is None:
            safe_name = "".join(ch if ch.isalnum() or ch in "-_ " else "_" for ch in workspace.project.name).strip() or "catalogo"
            output_path = project_path.parent / "exports" / f"{safe_name}_observacao_organizacao.txt"
        return self.observation.write_report(workspace, output_path)

    def observation_summary(self, workspace: Workspace) -> str:
        return self.observation.summary_text(workspace)

    def analyze_suggestions(self, workspace: Workspace):
        return self.suggestions.analyze(workspace)

    def export_suggestion_report(self, workspace: Workspace, project_path: Path, output_path: Path | None = None, analysis=None) -> Path:
        self.logger.info("Exporting suggestion report: %s", project_path)
        if output_path is None:
            safe_name = "".join(ch if ch.isalnum() or ch in "-_ " else "_" for ch in workspace.project.name).strip() or "catalogo"
            output_path = project_path.parent / "exports" / f"{safe_name}_sugestoes_intelligence.txt"
        analysis = analysis or self.suggestions.analyze(workspace)
        return self.suggestion_reports.write(workspace, analysis, output_path)

    def apply_suggestion(self, workspace: Workspace, suggestion_id: str):
        return self.suggestions.apply_suggestion(workspace, suggestion_id)

    def apply_suggestion_group(self, workspace: Workspace, group_id: str):
        return self.suggestions.apply_group(workspace, group_id)

    def apply_known_suggestions(self, workspace: Workspace, suggestions):
        return self.suggestions.apply_known_suggestions(workspace, suggestions)

    def apply_safe_suggestions(self, workspace: Workspace):
        return self.suggestions.apply_safe_corrections(workspace)
