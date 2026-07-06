from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image, UnidentifiedImageError


@dataclass(frozen=True, slots=True)
class ProductAnalysis:
    has_reference: bool
    has_image: bool
    has_side: bool
    side: str
    opposite_side: str
    supports_pair: bool
    supports_opposite: bool
    supports_showcase: bool
    supports_transparent: bool
    product_type: str
    description: str
    category: str
    automaker: str
    vehicle: str
    manufacturer: str
    reference_code: str

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


class ProductAnalyzer:
    """Deterministic product intelligence for visual prompt decisions."""

    RIGHT_SIDE = "direita"
    LEFT_SIDE = "esquerda"

    PRODUCT_TYPES = (
        "PARACHOQUE DIANTEIRO",
        "PARACHOQUE TRASEIRO",
        "PARACHOQUE",
        "FAROL",
        "LANTERNA",
        "RETROVISOR",
        "PARALAMA",
        "GRADE",
        "CAPO",
        "PISANTE",
        "MILHA",
        "PISCA",
        "MOLDURA",
    )

    RIGHT_RE = re.compile(r"\b(LADO\s+DIREIT[OA]|DIREIT[OA]|LD|DIR|RH|RIGHT)\b")
    LEFT_RE = re.compile(r"\b(LADO\s+ESQUERD[OA]|ESQUERD[OA]|LE|ESQ|LH|LEFT)\b")

    @classmethod
    def analyze(cls, card: dict, has_image: bool | None = None) -> ProductAnalysis:
        description = cls._clean(card.get("description"))
        category = cls._clean(card.get("category"))
        automaker = cls._clean(card.get("automaker"))
        vehicle = cls._clean(card.get("vehicle"))
        manufacturer = cls._clean(card.get("brand"))
        reference_code = cls._first_clean(
            card.get("manufacturer_code"),
            card.get("reference"),
            card.get("internal_reference"),
            card.get("code"),
        )
        raw_image_present = cls._has_current_image(card) if has_image is None else bool(has_image)
        image_present = cls.has_valid_reference(card, has_image=raw_image_present)

        side = cls._detect_side(description)

        opposite = cls.LEFT_SIDE if side == cls.RIGHT_SIDE else cls.RIGHT_SIDE if side == cls.LEFT_SIDE else ""
        product_type = cls._detect_product_type(description, category)

        return ProductAnalysis(
            has_reference=image_present,
            has_image=image_present,
            has_side=bool(side),
            side=side,
            opposite_side=opposite,
            supports_pair=bool(side),
            supports_opposite=bool(opposite),
            supports_showcase=True,
            supports_transparent=True,
            product_type=product_type,
            description=description,
            category=category,
            automaker=automaker,
            vehicle=vehicle,
            manufacturer=manufacturer,
            reference_code=reference_code,
        )

    @classmethod
    def _detect_side(cls, value: str) -> str:
        text = cls._normalize(value)
        if not text:
            return ""
        has_right = bool(cls.RIGHT_RE.search(text))
        has_left = bool(cls.LEFT_RE.search(text))
        if has_right and not has_left:
            return cls.RIGHT_SIDE
        if has_left and not has_right:
            return cls.LEFT_SIDE
        return ""

    @classmethod
    def _detect_product_type(cls, description: str, category: str) -> str:
        text = cls._normalize(f"{description} {category}")
        for candidate in cls.PRODUCT_TYPES:
            if cls._normalize(candidate) in text:
                return candidate
        words = re.findall(r"[A-Z0-9]+", text)
        return words[0] if words else "AUTOPECA"

    @staticmethod
    def _has_current_image(card: dict) -> bool:
        for key in ("source_image_path", "original_image_path", "print_image_path", "image_path", "thumb_path"):
            value = str(card.get(key) or "").strip()
            if value and Path(value).exists():
                return True
        return False

    @classmethod
    def has_valid_reference(cls, card: dict, has_image: bool | None = None) -> bool:
        image_present = cls._has_current_image(card) if has_image is None else bool(has_image)
        if not image_present:
            return False
        if cls._looks_like_placeholder(card):
            return False
        return cls._has_readable_image(card, allow_external=image_present)

    @staticmethod
    def _has_readable_image(card: dict, allow_external: bool = False) -> bool:
        checked_path = False
        for key in ("source_image_path", "original_image_path", "print_image_path", "image_path", "thumb_path"):
            raw = str(card.get(key) or "").strip()
            if not raw:
                continue
            checked_path = True
            path = Path(raw)
            if not path.exists() or not path.is_file():
                continue
            try:
                if path.stat().st_size <= 0:
                    continue
                with Image.open(path) as image:
                    image.verify()
                return True
            except (OSError, UnidentifiedImageError):
                continue
        return bool(allow_external and not checked_path)

    @classmethod
    def _looks_like_placeholder(cls, card: dict) -> bool:
        placeholder_terms = (
            "SEM IMAGEM",
            "SEMIMAGEM",
            "PLACEHOLDER",
            "IMAGEM PADRAO",
            "IMAGEMPADRAO",
            "IMAGEM DEFAULT",
            "IMAGE DEFAULT",
            "DEFAULT IMAGE",
            "NO IMAGE",
            "NOIMAGE",
            "IMAGE NOT AVAILABLE",
            "NOT AVAILABLE",
        )
        for key in ("source_image_path", "original_image_path", "print_image_path", "image_path", "thumb_path"):
            raw = str(card.get(key) or "").strip()
            if not raw:
                continue
            path = Path(raw)
            if not path.exists() or not path.is_file():
                continue
            return cls._value_matches_placeholder(raw, placeholder_terms)
        values: list[str] = []
        for key in ("image_source", "visual_source"):
            raw = str(card.get(key) or "").strip()
            if raw:
                values.append(raw)
        return cls._value_matches_placeholder(" ".join(values), placeholder_terms)

    @classmethod
    def _value_matches_placeholder(cls, value: str, placeholder_terms: tuple[str, ...]) -> bool:
        raw = str(value or "")
        path = Path(raw)
        normalized = cls._normalize(" ".join([raw, path.stem, path.name]))
        if not normalized:
            return False
        compact = normalized.replace(" ", "")
        return any(term in normalized or term.replace(" ", "") in compact for term in placeholder_terms)

    @classmethod
    def _first_clean(cls, *values: object) -> str:
        for value in values:
            clean = cls._clean(value)
            if clean:
                return clean
        return ""

    @staticmethod
    def _clean(value: object) -> str:
        return re.sub(r"\s+", " ", str(value or "").strip())

    @staticmethod
    def _normalize(value: str) -> str:
        text = unicodedata.normalize("NFKD", str(value or ""))
        text = "".join(char for char in text if not unicodedata.combining(char))
        return re.sub(r"[^A-Z0-9]+", " ", text.upper()).strip()
