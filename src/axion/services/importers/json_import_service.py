from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from axion.core.models.product import Product
from axion.services.importers.excel_import_service import ExcelImportService
from axion.services.importers.structure_enrichment import ProductStructureEnricher


class JsonImportService:
    """Lê produtos de JSON simples sem depender de formato rígido.

    Aceita:
    - lista direta de produtos
    - {"products": [...]}
    - {"produtos": [...]}
    """

    def __init__(self, enricher: ProductStructureEnricher | None = None) -> None:
        self.enricher = enricher or ProductStructureEnricher()

    def import_products(self, path: Path) -> list[Product]:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        rows = self._extract_rows(data)
        products: list[Product] = []
        mapper = ExcelImportService()
        for row in rows:
            if not isinstance(row, dict):
                continue
            normalized: dict[str, str] = {}
            for key, value in row.items():
                field = mapper.normalize_header(str(key))
                if field:
                    normalized[field] = self._safe(value)
            product = self.enricher.enrich(Product(**normalized))
            if product.code or product.description:
                products.append(product)
        return products

    def _extract_rows(self, data: Any) -> list[Any]:
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("products", "produtos", "items", "itens", "data"):
                value = data.get(key)
                if isinstance(value, list):
                    return value
        return []

    @staticmethod
    def _safe(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value).strip()
