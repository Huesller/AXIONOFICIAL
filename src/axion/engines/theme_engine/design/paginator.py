from __future__ import annotations

from dataclasses import dataclass
from math import floor

from axion.engines.theme_engine.design.models import PageMetrics, ProductCardMetrics


@dataclass(slots=True)
class CatalogPagePlan:
    section: str
    blocks: list[dict]

    @property
    def product_count(self) -> int:
        return sum(len(block.get("cards", [])) for block in self.blocks)


class CatalogPaginator:
    def __init__(self, page: PageMetrics, cards: ProductCardMetrics) -> None:
        self.page = page
        self.cards = cards

    def paginate(self, grouped_sections: list[tuple[str, list[tuple[str, list[dict]]]]]) -> list[CatalogPagePlan]:
        pages: list[CatalogPagePlan] = []
        for section, vehicles in grouped_sections:
            current_blocks: list[dict] = []
            used_height = 0

            def flush() -> None:
                nonlocal current_blocks, used_height
                if current_blocks:
                    pages.append(CatalogPagePlan(section=section, blocks=current_blocks))
                    current_blocks = []
                    used_height = 0

            for vehicle, source_cards in vehicles:
                offset = 0
                while offset < len(source_cards):
                    available = self.available_height - used_height
                    capacity = self._capacity_for_height(available)
                    if capacity <= 0:
                        flush()
                        continue

                    take = min(capacity, len(source_cards) - offset)
                    chunk = source_cards[offset : offset + take]
                    block_height = self.cards.block_height(len(chunk))
                    if block_height > available:
                        flush()
                        continue

                    current_blocks.append({"vehicle": vehicle, "cards": chunk})
                    used_height += block_height
                    offset += take

                    if offset < len(source_cards):
                        flush()
            flush()
        return pages

    @property
    def available_height(self) -> int:
        section_header = max(0, int(getattr(self.cards, "section_header_height", 0) or 0))
        return max(0, self.page.content_bottom - self.page.content_top - section_header)

    def _capacity_for_height(self, available_height: int) -> int:
        fixed = self.cards.heading_height + self.cards.heading_gap + self.cards.block_gap
        remaining = available_height - fixed
        if remaining < self.cards.card_height:
            return 0
        row_step = self.cards.card_height + self.cards.gap_y
        rows = 1 + floor((remaining - self.cards.card_height) / row_step)
        return max(0, rows * self.cards.columns)

    @staticmethod
    def chunks(values: list, size: int) -> list[list]:
        if size <= 0:
            raise ValueError("chunk size must be positive")
        return [values[index : index + size] for index in range(0, len(values), size)]

