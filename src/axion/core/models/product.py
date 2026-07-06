from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class Product:
    code: str = ""
    description: str = ""
    brand: str = ""
    automaker: str = ""
    vehicle: str = ""
    category: str = ""
    manufacturer_code: str = ""
    image_path: str = ""
    year_group: str = ""
    subtype: str = ""
    modifiers: list[str] = field(default_factory=list)
    parser_unknown_tokens: list[str] = field(default_factory=list)
    parser_confidence: int = 0

    def searchable_text(self) -> str:
        return " ".join(
            [
                self.code,
                self.description,
                self.brand,
                self.automaker,
                self.vehicle,
                self.category,
                self.year_group,
                self.subtype,
                " ".join(self.modifiers),
                self.manufacturer_code,
            ]
        ).lower()

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "description": self.description,
            "brand": self.brand,
            "automaker": self.automaker,
            "vehicle": self.vehicle,
            "category": self.category,
            "manufacturer_code": self.manufacturer_code,
            "image_path": self.image_path,
            "year_group": self.year_group,
            "subtype": self.subtype,
            "modifiers": list(self.modifiers),
            "parser_unknown_tokens": list(self.parser_unknown_tokens),
            "parser_confidence": self.parser_confidence,
        }
