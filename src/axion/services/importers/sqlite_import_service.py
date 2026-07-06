from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from axion.core.models.product import Product
from axion.services.importers.excel_import_service import ExcelImportService
from axion.services.importers.structure_enrichment import ProductStructureEnricher


class SqliteImportService:
    """Importa produtos de uma base SQLite existente.

    Procura uma tabela com sinais de produto e mapeia as colunas conhecidas.
    """

    def __init__(self, enricher: ProductStructureEnricher | None = None) -> None:
        self.enricher = enricher or ProductStructureEnricher()

    def import_products(self, path: Path) -> list[Product]:
        connection = sqlite3.connect(Path(path))
        connection.row_factory = sqlite3.Row
        try:
            table, mapping = self._find_product_table(connection)
            if not table:
                return []
            columns = ", ".join([f'"{column}"' for column in mapping.keys()])
            rows = connection.execute(f'SELECT {columns} FROM "{table}"').fetchall()
            products: list[Product] = []
            for row in rows:
                values = {field: self._safe(row[column]) for column, field in mapping.items()}
                product = self.enricher.enrich(Product(**values))
                if product.code or product.description:
                    products.append(product)
            return products
        finally:
            connection.close()

    def _find_product_table(self, connection: sqlite3.Connection) -> tuple[str | None, dict[str, str]]:
        tables = connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        mapper = ExcelImportService()
        best: tuple[str | None, dict[str, str]] = (None, {})
        best_score = 0
        for table_row in tables:
            table_name = str(table_row["name"])
            if table_name.startswith("sqlite_"):
                continue
            columns_info = connection.execute(f'PRAGMA table_info("{table_name}")').fetchall()
            mapping: dict[str, str] = {}
            for col in columns_info:
                column_name = str(col["name"])
                field = mapper.normalize_header(column_name)
                if field:
                    mapping[column_name] = field
            score = len(set(mapping.values()))
            if {"code", "description"}.issubset(set(mapping.values())) and score > best_score:
                best = (table_name, mapping)
                best_score = score
        return best

    @staticmethod
    def _safe(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value).strip()
