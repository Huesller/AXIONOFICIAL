from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from copy import deepcopy
from datetime import date

from axion.core.workspace.workspace import Workspace
from axion.engines.theme_engine.design.paginator import CatalogPaginator
from axion.engines.theme_engine.design.registry import DESIGN_REGISTRY, DesignRegistry
from axion.engines.render_engine.pdf.engine.pdf_document import PageKind, PdfDocument, PdfPage


class CatalogPdfBuilder:
    DEFAULT_COLUMNS = 3
    INDEX_ENTRIES_PER_PAGE = 52
    BRANDS_PER_PAGE = 10

    GENERIC_VEHICLE_WORDS = {
        "TAMPA",
        "ALARGADOR",
        "PARABARRO",
        "PARACHOQUE",
        "PARA-CHOQUE",
        "GRADE",
        "FAROL",
        "LANTERNA",
        "RETROVISOR",
        "MOLDURA",
        "SUPORTE",
        "GUIA",
        "FRISO",
        "PAINEL",
        "PUXADOR",
        "ESGUICHO",
        "DEFLETOR",
        "KIT",
        "SPOILER",
        "CAPA",
        "COBERTURA",
        "CROMO",
        "FRONTAL",
        "TRASEIRA",
        "LATERAL",
        "ALMA",
        "ARO",
        "ACABAMENTO",
        "QUEBRA",
        "MILHA",
    }

    def __init__(self, registry: DesignRegistry | None = None) -> None:
        self.registry = registry or DESIGN_REGISTRY

    def build_from_workspace(self, workspace: Workspace) -> PdfDocument:
        cards = self.collect_cards(workspace)
        source_cards = list(cards)
        if workspace.settings.get("merge_left_right", True):
            cards = self.merge_left_right_cards(cards)

        grouped = self.group_cards(cards, workspace)
        pdf_theme = str(workspace.settings.get("pdf_theme") or self.registry.DEFAULT_PDF_THEME)
        default_columns = int(self.registry.get_pdf_theme(pdf_theme)["columns"])
        try:
            columns = int(workspace.settings.get("preview_columns") or default_columns)
        except (TypeError, ValueError):
            columns = default_columns
        columns = max(1, min(6, columns))

        context = self.registry.layout_context(
            workspace.project.name,
            "",
            workspace.settings,
            columns,
        )
        paginator = CatalogPaginator(context.page, context.cards)
        ordered_sections = [
            (
                automaker,
                [
                    (vehicle, grouped[automaker][vehicle])
                    for vehicle in self._sort_vehicles(grouped[automaker], workspace)
                ],
            )
            for automaker in self._sort_automakers(grouped, workspace)
        ]
        plans = paginator.paginate(ordered_sections)
        content_pages = [
            PdfPage(
                title=plan.section,
                items=plan.blocks,
                kind=PageKind.CATALOG,
                payload={"product_count": plan.product_count},
            )
            for plan in plans
        ]

        include_cover = bool(workspace.settings.get("pdf_include_cover", True))
        include_institutional = bool(workspace.settings.get("pdf_include_institutional", False))
        include_index = bool(workspace.settings.get("pdf_include_index", True))
        institutional_paths = self._institutional_paths(workspace.settings)
        auto_brand_page = bool(workspace.settings.get("institutional_auto_brand_page", False))

        cover_payload = self._cover_payload(source_cards)
        institutional_pages = self._institutional_pages(
            include_institutional,
            institutional_paths,
            cover_payload,
        )
        brand_pages = self._brand_pages(cards) if include_institutional and auto_brand_page else []
        index_page_count = (
            len(CatalogPaginator.chunks(list(grouped), self.INDEX_ENTRIES_PER_PAGE))
            if include_index and grouped
            else 0
        )
        prefix_count = int(include_cover) + len(institutional_pages) + len(brand_pages) + index_page_count

        section_offsets: dict[str, int] = {}
        for content_index, page in enumerate(content_pages):
            section_offsets.setdefault(page.title, content_index)

        index_entries = []
        for automaker in self._sort_automakers(grouped, workspace):
            page_no = prefix_count + section_offsets.get(automaker, 0) + 1
            index_entries.append(
                (
                    automaker,
                    sum(len(vehicle_cards) for vehicle_cards in grouped[automaker].values()),
                    len(grouped[automaker]),
                    page_no,
                )
            )
        index_pages = [
            PdfPage(
                title="INDICE",
                kind=PageKind.INDEX,
                payload={"entries": chunk},
            )
            for chunk in CatalogPaginator.chunks(index_entries, self.INDEX_ENTRIES_PER_PAGE)
        ] if include_index and index_entries else []

        pages: list[PdfPage] = []
        if include_cover:
            pages.append(PdfPage(title="CAPA", kind=PageKind.COVER, payload=cover_payload))
        pages.extend(institutional_pages)
        pages.extend(brand_pages)
        pages.extend(index_pages)
        pages.extend(content_pages)

        return PdfDocument(
            title=workspace.project.name,
            pages=pages,
            settings=dict(workspace.settings),
            columns=columns,
        )

    @staticmethod
    def collect_cards(workspace: Workspace) -> list[dict]:
        return [
            card
            for page in workspace.pages
            for card in page.get("cards", [])
        ]

    def group_cards(
        self,
        cards: list[dict],
        workspace: Workspace,
    ) -> dict[str, dict[str, list[dict]]]:
        grouped: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
        for card in cards:
            automaker, vehicle = self.display_group(card, workspace)
            grouped[automaker][vehicle].append(card)
        return grouped

    def display_group(
        self,
        card: dict,
        workspace: Workspace | None = None,
    ) -> tuple[str, str]:
        automaker = self.normalize_automaker(card.get("automaker"))
        vehicle = str(card.get("vehicle") or "Sem veiculo").strip()
        upper_vehicle = vehicle.upper().strip()
        first_word = upper_vehicle.split()[0] if upper_vehicle else ""
        if first_word in self.GENERIC_VEHICLE_WORDS or upper_vehicle in self.GENERIC_VEHICLE_WORDS:
            vehicle = self._infer_vehicle_from_description(card) or "Sem veiculo / revisar"
        group_mode = self._setting_key(workspace.settings.get("catalog_group")) if workspace else ""
        if "ano" in group_mode:
            vehicle = f"{vehicle} - {self._extract_year_group(card)}"
        return automaker, vehicle

    @staticmethod
    def normalize_automaker(value) -> str:
        text = str(value or "Sem montadora").strip().upper()
        aliases = {
            "VW": "VOLKSWAGEN",
            "VOLKS": "VOLKSWAGEN",
            "GM": "CHEVROLET",
            "CHEVROLET/GM": "CHEVROLET",
            "M. BENZ": "MERCEDES",
            "MERCEDES BENZ": "MERCEDES",
        }
        return aliases.get(text, text)

    def merge_left_right_cards(self, cards: list[dict]) -> list[dict]:
        buckets: dict[tuple, list[dict]] = {}
        for card in cards:
            key = self._merge_key(card)
            if key:
                buckets.setdefault(key, []).append(card)

        merged_for_uid: dict[str, dict] = {}
        for group in buckets.values():
            right = [item for item in group if self._detect_side(str(item.get("description") or "")) == "D"]
            left = [item for item in group if self._detect_side(str(item.get("description") or "")) == "E"]
            for right_card, left_card in zip(right, left):
                base = deepcopy(right_card)
                codes = [
                    str(right_card.get("code") or "").strip(),
                    str(left_card.get("code") or "").strip(),
                ]
                manufacturers = [
                    str(right_card.get("manufacturer_code") or "").strip(),
                    str(left_card.get("manufacturer_code") or "").strip(),
                ]
                base["code"] = " / ".join(value for value in codes if value)
                base["manufacturer_code"] = " / ".join(value for value in manufacturers if value)
                base["description"] = f"{self._clean_side_text(str(right_card.get('description') or ''))} DIREITO / ESQUERDO"
                base["brand"] = self._normalize_brand(base.get("brand"))
                base["__merged"] = True
                base["__source_uids"] = [
                    str(right_card.get("__uid") or id(right_card)),
                    str(left_card.get("__uid") or id(left_card)),
                ]
                base["__uid"] = f"merge_{base.get('code', '')}_{len(merged_for_uid)}"
                merged_for_uid[str(right_card.get("__uid") or id(right_card))] = base
                merged_for_uid[str(left_card.get("__uid") or id(left_card))] = base

        result: list[dict] = []
        consumed: set[int] = set()
        for card in cards:
            uid = str(card.get("__uid") or id(card))
            merged = merged_for_uid.get(uid)
            if merged:
                if id(merged) not in consumed:
                    result.append(merged)
                    consumed.add(id(merged))
            else:
                result.append(card)
        return result

    def _institutional_pages(self, enabled: bool, paths: list[str], cover_payload: dict | None = None) -> list[PdfPage]:
        if not enabled:
            return []
        if not paths:
            return [PdfPage(title="INSTITUCIONAL", kind=PageKind.INSTITUTIONAL, payload=cover_payload or {})]
        return [
            PdfPage(
                title=f"INSTITUCIONAL {index}",
                kind=PageKind.INSTITUTIONAL,
                payload={"path": path, **(cover_payload or {})},
            )
            for index, path in enumerate(paths, start=1)
        ]

    def _brand_pages(self, cards: list[dict]) -> list[PdfPage]:
        brands = self._brand_summary(cards)
        chunks = CatalogPaginator.chunks(brands, self.BRANDS_PER_PAGE)
        return [
            PdfPage(
                title="MARCAS" if index == 1 else f"MARCAS {index}",
                kind=PageKind.BRANDS,
                payload={
                    "brands": chunk,
                    "continuation": index > 1,
                    "part": index,
                    "parts": len(chunks),
                },
            )
            for index, chunk in enumerate(chunks, start=1)
        ]

    @classmethod
    def _cover_payload(cls, cards: list[dict]) -> dict:
        categories = {str(card.get("category") or "").strip() for card in cards if str(card.get("category") or "").strip()}
        brands = {str(card.get("brand") or "").strip() for card in cards if str(card.get("brand") or "").strip()}
        lines = {
            str(card.get("vehicle") or card.get("automaker") or "").strip()
            for card in cards
            if str(card.get("vehicle") or card.get("automaker") or "").strip()
        }
        years: list[int] = []
        for card in cards:
            years.extend(int(value) for value in re.findall(r"(?:19|20)\d{2}", str(card.get("description") or "")))
        if years:
            year_label = str(min(years)) if min(years) == max(years) else f"{min(years)}-{max(years)}"
        else:
            year_label = str(date.today().year)
        return {
            "products": len(cards),
            "categories": len(categories),
            "brands": len(brands),
            "lines": len(lines),
            "year": year_label,
        }

    @staticmethod
    def _institutional_paths(settings: dict) -> list[str]:
        raw = settings.get("institutional_custom_paths")
        if isinstance(raw, list):
            return [str(value) for value in raw if str(value).strip()]
        legacy = str(settings.get("institutional_custom_path") or "").strip()
        return [legacy] if legacy else []

    @staticmethod
    def _brand_summary(cards: list[dict]) -> list[tuple[str, int]]:
        counts: dict[str, int] = {}
        for card in cards:
            brand = CatalogPdfBuilder._normalize_brand(card.get("brand")) or "SEM MARCA"
            counts[brand] = counts.get(brand, 0) + 1
        return sorted(counts.items())

    @staticmethod
    def _normalize_year_group(value) -> str:
        text = str(value or "").strip()
        if not text:
            return ""
        years = re.findall(r"(?:19|20)\d{2}", text)
        if len(years) >= 2:
            return f"{years[0]} A {years[1]}"
        if len(years) == 1:
            return years[0]
        if re.search(r"ano\s+n[aã]o\s+informado|ano\s+nao\s+informado", text, re.IGNORECASE):
            return "Ano nao informado"
        return text

    @classmethod
    def _extract_year_group(cls, card: dict) -> str:
        explicit_year = cls._normalize_year_group(card.get("year_group") or card.get("__year_group"))
        if explicit_year:
            return explicit_year
        years = re.findall(r"(?:19|20)\d{2}", str(card.get("description") or ""))
        if len(years) >= 2:
            return f"{years[0]} A {years[1]}"
        if len(years) == 1:
            return years[0]
        return "Ano nao informado"

    @staticmethod
    def _infer_vehicle_from_description(card: dict) -> str | None:
        description = str(card.get("description") or "").upper()
        known_models = [
            "GOL VOYAGE",
            "GOLF GTI",
            "GOLF",
            "VOYAGE",
            "FOX",
            "SPACEFOX",
            "CROSSFOX",
            "AMAROK",
            "JETTA",
            "POLO VIRTUS",
            "POLO",
            "VIRTUS",
            "C4 PALLAS",
            "C4 CACTUS",
            "C4 LOUNGE",
            "C4",
            "C3 AIRCROSS",
            "C3",
            "BERLINGO",
            "A3",
            "A4",
            "X1",
            "SERIE 3",
            "KANGOO",
            "KWID",
            "SANDERO",
            "LOGAN",
            "DUSTER",
            "COROLLA",
            "HILUX",
            "SW4",
            "CIVIC",
            "FIT",
            "HR-V",
            "HB20",
            "ONIX",
            "PRISMA",
            "CRUZE",
            "S10",
            "RANGER",
            "ECOSPORT",
            "FIESTA",
            "KA",
            "FOCUS",
            "UNO",
            "PALIO",
            "STRADA",
            "SIENA",
            "TORO",
            "RENEGADE",
            "COMPASS",
            "FRONTIER",
            "KICKS",
        ]
        padded = f" {description} "
        for model in known_models:
            if f" {model} " in padded:
                return model.title()
        return None

    def _sort_automakers(self, grouped: dict, workspace: Workspace) -> list[str]:
        mode = self._setting_key(workspace.settings.get("catalog_sort"))
        keys = list(grouped)
        if mode == "quantidade de produtos":
            return sorted(
                keys,
                key=lambda name: sum(len(cards) for cards in grouped[name].values()),
                reverse=True,
            )
        if mode == "quantidade de veiculos":
            return sorted(keys, key=lambda name: len(grouped[name]), reverse=True)
        return sorted(keys)

    def _sort_vehicles(self, vehicles: dict, workspace: Workspace) -> list[str]:
        mode = self._setting_key(workspace.settings.get("catalog_sort"))
        keys = list(vehicles)
        if mode == "quantidade de produtos":
            return sorted(keys, key=lambda name: len(vehicles[name]), reverse=True)
        return sorted(keys)

    @staticmethod
    def _setting_key(value) -> str:
        normalized = unicodedata.normalize("NFKD", str(value or ""))
        return "".join(
            character
            for character in normalized
            if not unicodedata.combining(character)
        ).lower().strip()

    def _merge_key(self, card: dict) -> tuple | None:
        description = str(card.get("description") or "")
        if not self._detect_side(description):
            return None
        return (
            self._clean_side_text(description),
            self._normalize_brand(card.get("brand")),
            str(card.get("automaker") or "").upper().strip(),
            str(card.get("vehicle") or "").upper().strip(),
            str(card.get("category") or "").upper().strip(),
        )

    @staticmethod
    def _normalize_brand(value) -> str:
        normalized = str(value or "").upper().strip()
        if "TYC" in normalized:
            return "TYC"
        if "RETOV" in normalized:
            return "RETOV"
        if "RIDA" in normalized:
            return "RIDA"
        return normalized

    @staticmethod
    def _detect_side(description: str) -> str | None:
        text = f" {description.upper()} "
        if re.search(r"\b(DIREITO|DIREITA|DIANTEIRO DIREITO|TRASEIRO DIREITO|LD|LADO DIREITO)\b", text):
            return "D"
        if re.search(r"\b(ESQUERDO|ESQUERDA|DIANTEIRO ESQUERDO|TRASEIRO ESQUERDO|LE|LADO ESQUERDO)\b", text):
            return "E"
        return None

    @staticmethod
    def _clean_side_text(description: str) -> str:
        text = description.upper()
        for pattern in (
            r"\bDIANTEIR[OA]\s+DIREIT[OA]\b",
            r"\bDIANTEIR[OA]\s+ESQUERD[OA]\b",
            r"\bTRASEIR[OA]\s+DIREIT[OA]\b",
            r"\bTRASEIR[OA]\s+ESQUERD[OA]\b",
            r"\b(LADO\s+)?DIREIT[OA]\b",
            r"\b(LADO\s+)?ESQUERD[OA]\b",
            r"\bLD\b|\bLE\b",
        ):
            text = re.sub(pattern, "", text)
        return re.sub(r"\s+", " ", text).strip(" -/")
