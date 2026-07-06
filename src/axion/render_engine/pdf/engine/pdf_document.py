from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class PageKind(str, Enum):
    COVER = "cover"
    INSTITUTIONAL = "institutional"
    BRANDS = "brands"
    INDEX = "index"
    CATALOG = "catalog"


@dataclass
class PdfPage:
    title: str
    items: list[dict] = field(default_factory=list)
    kind: PageKind = PageKind.CATALOG
    payload: dict = field(default_factory=dict)


@dataclass
class PdfDocument:
    title: str
    pages: list[PdfPage] = field(default_factory=list)
    output_path: Path | None = None
    settings: dict = field(default_factory=dict)
    columns: int = 4

    @property
    def product_count(self) -> int:
        return sum(
            len(block.get("cards", []))
            for page in self.pages
            if page.kind == PageKind.CATALOG
            for block in page.items
        )
