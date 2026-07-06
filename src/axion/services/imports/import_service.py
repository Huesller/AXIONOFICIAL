from __future__ import annotations

from pathlib import Path

from axion.core.models.product import Product
from axion.services.importers.client_package_import_service import ClientPackageImportService, ClientPackageResult
from axion.services.importers.excel_import_service import ExcelImportService
from axion.services.importers.import_preview_service import ImportPreviewResult, ImportPreviewService
from axion.services.importers.json_import_service import JsonImportService
from axion.services.importers.sqlite_import_service import SqliteImportService
from axion.shared.events import AxionEvents, EventBus, GLOBAL_EVENT_BUS


class ImportService:
    """Facade única para entrada de dados da AXION."""

    def __init__(self, event_bus: EventBus | None = None) -> None:
        self.event_bus = event_bus or GLOBAL_EVENT_BUS
        self.excel_importer = ExcelImportService()
        self.package_importer = ClientPackageImportService()
        self.preview_importer = ImportPreviewService()
        self.json_importer = JsonImportService()
        self.sqlite_importer = SqliteImportService()

    def preview_source(self, source_path: Path, existing_db_path: Path | None = None) -> ImportPreviewResult:
        return self.preview_importer.preview(source_path, existing_db_path)

    def import_excel(self, excel_path: Path) -> list[Product]:
        return self.excel_importer.import_products(excel_path)

    def import_client_package(self, package_path: Path, project_dir: Path) -> ClientPackageResult:
        return self.package_importer.import_package(package_path, project_dir)

    def import_source(self, source_path: Path, project_dir: Path) -> tuple[list[Product], dict]:
        source_path = Path(source_path)
        project_dir = Path(project_dir)
        self.event_bus.publish(
            AxionEvents.IMPORT_STARTED,
            source_path=str(source_path),
            project_dir=str(project_dir),
            suffix=source_path.suffix.lower(),
        )

        try:
            products, metadata = self._import_source(source_path, project_dir)
        except Exception as exc:
            self.event_bus.publish(
                AxionEvents.IMPORT_FAILED,
                source_path=str(source_path),
                project_dir=str(project_dir),
                error=str(exc),
                error_type=exc.__class__.__name__,
            )
            raise

        self.event_bus.publish(
            AxionEvents.IMPORT_COMPLETED,
            source_path=str(source_path),
            project_dir=str(project_dir),
            source_type=metadata.get("source_type"),
            product_count=len(products),
        )
        self.event_bus.publish(
            AxionEvents.CATALOG_UPDATED,
            project_dir=str(project_dir),
            source_path=str(source_path),
            product_count=len(products),
        )
        copied_images = metadata.get("copied_images")
        if copied_images:
            self.event_bus.publish(
                AxionEvents.ASSET_IMPORTED,
                project_dir=str(project_dir),
                source_path=str(source_path),
                asset_type="image",
                count=copied_images,
            )
        return products, metadata

    def _import_source(self, source_path: Path, project_dir: Path) -> tuple[list[Product], dict]:
        suffix = source_path.suffix.lower()
        if suffix == ".zip":
            result = self.import_client_package(source_path, project_dir)
            return result.products, {
                "source_type": "ZIP",
                "excel_path": str(result.excel_path),
                "images_dir": str(result.images_dir or ""),
                "copied_images": result.copied_images,
                "missing_images": result.missing_images,
                "review_products": result.review_products,
                "brands": result.brands,
            }
        if suffix in {".xlsx", ".xlsm"}:
            result = self.import_client_package(source_path, project_dir)
            return result.products, {
                "source_type": "Excel",
                "excel_path": str(result.excel_path),
                "images_dir": str(result.images_dir or ""),
                "copied_images": result.copied_images,
                "missing_images": result.missing_images,
                "review_products": result.review_products,
                "brands": result.brands,
            }
        if suffix == ".json":
            return self.json_importer.import_products(source_path), {"source_type": "JSON"}
        if suffix in {".db", ".sqlite", ".sqlite3"}:
            return self.sqlite_importer.import_products(source_path), {"source_type": "SQLite"}
        raise ValueError("Formato não suportado. Use ZIP, Excel, SQLite ou JSON.")
