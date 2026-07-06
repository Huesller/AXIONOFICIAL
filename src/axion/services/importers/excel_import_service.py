from __future__ import annotations

from pathlib import Path
from typing import Any
import unicodedata

from openpyxl import load_workbook

from axion.core.models.product import Product
from axion.services.importers.structure_enrichment import ProductStructureEnricher


class ExcelImportService:
    COLUMN_MAP = {
        "Codigo": "code",
        "Código": "code",
        "CODIGO": "code",
        "COD": "code",
        "Descricao": "description",
        "Descrição": "description",
        "DESCRICAO": "description",
        "Marca_Produto": "brand",
        "Marca Produto": "brand",
        "Marca": "brand",
        "MARCA": "brand",
        "Montadora": "automaker",
        "MONTADORA": "automaker",
        "Veiculo": "vehicle",
        "Veículo": "vehicle",
        "VEICULO": "vehicle",
        "Categoria": "category",
        "CATEGORIA": "category",
        "Codigo_Fabricacao": "manufacturer_code",
        "Codigo Fabricacao": "manufacturer_code",
        "Código Fabricação": "manufacturer_code",
        "COD FAB": "manufacturer_code",
        "Imagem": "image_path",
        "IMAGEM": "image_path",
        "Arquivo_Imagem_Origem": "image_path",
    }

    def __init__(self, enricher: ProductStructureEnricher | None = None) -> None:
        self.enricher = enricher or ProductStructureEnricher()

    def import_products(self, path: Path) -> list[Product]:
        workbook = load_workbook(path, read_only=True, data_only=True)
        products: list[Product] = []

        product_sheets = []
        for sheet in workbook.worksheets:
            rows = sheet.iter_rows(values_only=True)
            headers = next(rows, None)
            if not headers:
                continue
            indexes = self._header_indexes(headers)
            if self._is_product_sheet(indexes):
                product_sheets.append((sheet, indexes))

        preferred = [item for item in product_sheets if "BASE_MESTRE" in item[0].title.upper() or "PRODUTOS" in item[0].title.upper()]
        sheets_to_import = preferred[:1] if preferred else product_sheets[:1]

        for sheet, indexes in sheets_to_import:
            rows = sheet.iter_rows(values_only=True)
            next(rows, None)
            for row in rows:
                product = self._row_to_product(row, indexes)
                if product.code or product.description:
                    products.append(product)

        workbook.close()
        return products

    def _is_product_sheet(self, indexes: dict[str, int]) -> bool:
        required = {"code", "description"}
        product_signals = {"automaker", "vehicle", "brand"}
        return required.issubset(indexes) and bool(product_signals.intersection(indexes))

    def _header_indexes(self, headers: tuple[Any, ...]) -> dict[str, int]:
        indexes: dict[str, int] = {}
        for index, header in enumerate(headers):
            field = self.normalize_header(str(header or ""))
            if field:
                indexes[field] = index

        return indexes

    def normalize_header(self, header: str) -> str | None:
        raw = str(header or "").strip()
        field = self.COLUMN_MAP.get(raw)
        if field:
            return field

        normalized = unicodedata.normalize("NFKD", raw)
        normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
        normalized = normalized.upper().replace("_", " ").replace("-", " ").strip()
        normalized = " ".join(normalized.split())

        aliases = {
            "CODE": "code",
            "COD": "code",
            "CODIGO": "code",
            "COD PRODUTO": "code",
            "CODIGO PRODUTO": "code",
            "SKU": "code",
            "ID": "code",
            "REFERENCIA": "code",
            "DESCRIPTION": "description",
            "DESCRICAO": "description",
            "DESCRICAO PRODUTO": "description",
            "PRODUTO": "description",
            "NOME": "description",
            "TITULO": "description",
            "BRAND": "brand",
            "MARCA": "brand",
            "MARCA PRODUTO": "brand",
            "FABRICANTE": "brand",
            "LINHA": "brand",
            "AUTOMAKER": "automaker",
            "MONTADORA": "automaker",
            "MARCA VEICULO": "automaker",
            "VEHICLE": "vehicle",
            "VEICULO": "vehicle",
            "CARRO": "vehicle",
            "MODELO": "vehicle",
            "APLICACAO": "vehicle",
            "CATEGORY": "category",
            "CATEGORIA": "category",
            "GRUPO": "category",
            "FAMILIA": "category",
            "MANUFACTURER CODE": "manufacturer_code",
            "MANUFACTURER_CODE": "manufacturer_code",
            "CODIGO FABRICACAO": "manufacturer_code",
            "CODIGO FABRICANTE": "manufacturer_code",
            "COD FAB": "manufacturer_code",
            "OEM": "manufacturer_code",
            "ORIGINAL": "manufacturer_code",
            "IMAGE PATH": "image_path",
            "IMAGE_PATH": "image_path",
            "IMAGEM": "image_path",
            "FOTO": "image_path",
            "ARQUIVO IMAGEM": "image_path",
            "ARQUIVO IMAGEM ORIGEM": "image_path",
            "IMAGE": "image_path",
        }
        return aliases.get(normalized)

    def _row_to_product(self, row: tuple[Any, ...], indexes: dict[str, int]) -> Product:
        values = {}
        for field, index in indexes.items():
            if index < len(row):
                values[field] = self._safe(row[index])
        return self.enricher.enrich(Product(**values))

    @staticmethod
    def _safe(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value).strip()
