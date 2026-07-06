from __future__ import annotations

from axion.core.models.product import Product
from axion.core.parser import StructureParser


class ProductStructureEnricher:
    """Aplica AXION Intelligence nos produtos importados.

    A categoria importada pelo cliente não é fonte da verdade estrutural.
    Ela entra apenas como texto de apoio para o parser descobrir veículo,
    peça, modificadores e anos.

    BUILD 4.3.5.3:
    - normaliza todos os textos visíveis do catálogo para MAIÚSCULO;
    - preserva image_path sem upper() para não quebrar caminho de arquivo;
    - mantém categoria final vinda do Parser/Knowledge, não da planilha.
    """

    def __init__(self, parser: StructureParser | None = None) -> None:
        self.parser = parser or StructureParser()

    def enrich(self, product: Product) -> Product:
        source_text = self._source_text(product)
        parsed = self.parser.parse(source_text)

        if parsed.automaker:
            product.automaker = self._catalog_text(parsed.automaker)
        else:
            product.automaker = self._catalog_text(product.automaker)

        if parsed.vehicle:
            product.vehicle = self._catalog_text(parsed.vehicle)
        else:
            product.vehicle = self._catalog_text(product.vehicle)

        if parsed.category:
            product.category = self._catalog_text(parsed.category)
        else:
            product.category = ""

        product.year_group = self._catalog_text(parsed.year_group)
        product.subtype = self._catalog_text(parsed.subtype)
        product.modifiers = [self._catalog_text(modifier) for modifier in parsed.modifiers if self._catalog_text(modifier)]
        product.parser_unknown_tokens = [
            self._catalog_text(token)
            for token in parsed.unknown_tokens
            if self._catalog_text(token)
        ]
        product.parser_confidence = parsed.confidence

        product.code = self._catalog_text(product.code)
        product.description = self._catalog_text(product.description)
        product.brand = self._catalog_text(product.brand)
        product.manufacturer_code = self._catalog_text(product.manufacturer_code)
        product.image_path = self._clean(product.image_path)
        return product

    @classmethod
    def _source_text(cls, product: Product) -> str:
        return " ".join(
            value
            for value in [
                cls._clean(product.description),
                cls._clean(product.category),
                cls._clean(product.vehicle),
                cls._clean(product.automaker),
                cls._clean(product.brand),
                cls._clean(product.manufacturer_code),
            ]
            if value
        )

    @staticmethod
    def _clean(value: object) -> str:
        return " ".join(str(value or "").replace("\n", " ").replace("\r", " ").split()).strip()

    @classmethod
    def _catalog_text(cls, value: object) -> str:
        return cls._clean(value).upper()
