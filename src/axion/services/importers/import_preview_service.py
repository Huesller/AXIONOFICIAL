from __future__ import annotations

import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from axion.core.models.product import Product
from axion.database.connection import connect_database
from axion.database.repositories.product_repository import ProductRepository
from axion.services.importers.client_package_import_service import ClientPackageImportService
from axion.services.importers.excel_import_service import ExcelImportService
from axion.services.importers.json_import_service import JsonImportService
from axion.services.importers.sqlite_import_service import SqliteImportService


@dataclass(slots=True)
class ImportPreviewResult:
    source_path: Path
    source_type: str
    excel_path: Path | None = None
    products: list[Product] = field(default_factory=list)
    image_files: int = 0
    mapped_fields: list[str] = field(default_factory=list)
    duplicate_codes: int = 0
    missing_code: int = 0
    missing_description: int = 0
    missing_images: int = 0
    existing_matches: int = 0
    new_products: int = 0
    update_products: int = 0
    warnings: list[str] = field(default_factory=list)

    @property
    def total_products(self) -> int:
        return len(self.products)

    @property
    def can_import(self) -> bool:
        return self.total_products > 0 and self.missing_code < self.total_products


class ImportPreviewService:
    IMAGE_EXTENSIONS = ClientPackageImportService.IMAGE_EXTENSIONS

    def preview(self, source_path: Path, existing_db_path: Path | None = None) -> ImportPreviewResult:
        source_path = Path(source_path)
        suffix = source_path.suffix.lower()
        if suffix == ".zip":
            return self._preview_zip(source_path, existing_db_path)
        if suffix in {".xlsx", ".xlsm"}:
            products = ExcelImportService().import_products(source_path)
            return self._build_result(source_path, "Excel", products, source_path, 0, existing_db_path)
        if suffix == ".json":
            products = JsonImportService().import_products(source_path)
            return self._build_result(source_path, "JSON", products, None, 0, existing_db_path)
        if suffix in {".db", ".sqlite", ".sqlite3"}:
            products = SqliteImportService().import_products(source_path)
            return self._build_result(source_path, "SQLite", products, None, 0, existing_db_path)
        raise ValueError("Formato não suportado. Use ZIP, Excel, SQLite ou JSON.")

    def _preview_zip(self, source_path: Path, existing_db_path: Path | None) -> ImportPreviewResult:
        with tempfile.TemporaryDirectory(prefix="axion_preview_") as tmp:
            tmp_path = Path(tmp)
            with zipfile.ZipFile(source_path) as zip_file:
                zip_file.extractall(tmp_path)
            package = ClientPackageImportService()
            excel_path = package._find_excel(tmp_path)
            if excel_path is None:
                raise FileNotFoundError("Nenhuma planilha .xlsx encontrada dentro do ZIP.")
            image_files = len(package._find_images(tmp_path))
            products = ExcelImportService().import_products(excel_path)
            return self._build_result(source_path, "ZIP", products, excel_path, image_files, existing_db_path)

    def _build_result(
        self,
        source_path: Path,
        source_type: str,
        products: list[Product],
        excel_path: Path | None,
        image_files: int,
        existing_db_path: Path | None,
    ) -> ImportPreviewResult:
        seen: set[str] = set()
        duplicate_codes = 0
        for product in products:
            code = product.code.strip().upper()
            if not code:
                continue
            if code in seen:
                duplicate_codes += 1
            seen.add(code)

        existing_codes: set[str] = set()
        if existing_db_path and Path(existing_db_path).exists():
            with connect_database(Path(existing_db_path)) as connection:
                existing_codes = ProductRepository(connection).existing_codes()

        incoming_codes = {p.code.strip().upper() for p in products if p.code.strip()}
        update_products = len(incoming_codes.intersection(existing_codes))
        new_products = len(incoming_codes - existing_codes)
        mapped_fields = self._mapped_fields(products)
        missing_code = sum(1 for p in products if not p.code.strip())
        missing_description = sum(1 for p in products if not p.description.strip())
        missing_images = sum(1 for p in products if not p.image_path.strip())

        warnings: list[str] = []
        if duplicate_codes:
            warnings.append(f"{duplicate_codes} códigos duplicados no arquivo.")
        if missing_code:
            warnings.append(f"{missing_code} produtos sem código.")
        if missing_description:
            warnings.append(f"{missing_description} produtos sem descrição.")
        if missing_images:
            warnings.append(f"{missing_images} produtos sem imagem informada.")
        if not products:
            warnings.append("Nenhum produto encontrado na origem selecionada.")

        return ImportPreviewResult(
            source_path=source_path,
            source_type=source_type,
            excel_path=excel_path,
            products=products,
            image_files=image_files,
            mapped_fields=mapped_fields,
            duplicate_codes=duplicate_codes,
            missing_code=missing_code,
            missing_description=missing_description,
            missing_images=missing_images,
            existing_matches=update_products,
            new_products=new_products,
            update_products=update_products,
            warnings=warnings,
        )

    def _mapped_fields(self, products: list[Product]) -> list[str]:
        fields = []
        checks = {
            "Código": lambda p: p.code,
            "Descrição": lambda p: p.description,
            "Marca": lambda p: p.brand,
            "Montadora": lambda p: p.automaker,
            "Veículo": lambda p: p.vehicle,
            "Categoria": lambda p: p.category,
            "Código Fabricante": lambda p: p.manufacturer_code,
            "Imagem": lambda p: p.image_path,
        }
        for label, getter in checks.items():
            if any(str(getter(product)).strip() for product in products[:200]):
                fields.append(label)
        return fields
