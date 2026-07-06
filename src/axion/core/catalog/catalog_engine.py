from __future__ import annotations

import re
from pathlib import Path

from axion.core.models.product import Product
from axion.core.workspace.workspace import Workspace


class CatalogEngine:
    def generate(self, workspace: Workspace, products: list[Product]) -> Workspace:
        previous_cards = self._index_existing_cards(workspace)
        cards: list[dict] = []

        for product in products:
            card = product.to_dict()
            previous = self._find_previous_card(card, previous_cards)
            if previous:
                for key in ("image_path", "thumb_path", "ai_image_path", "visual_ai_path"):
                    if previous.get(key) and not card.get(key):
                        card[key] = previous[key]
            cards.append(card)

        chunk_size = 500
        workspace.pages = [
            {
                "name": f"Produtos {index // chunk_size + 1}",
                "cards": cards[index : index + chunk_size],
            }
            for index in range(0, len(cards), chunk_size)
        ] or [{"name": "Produtos", "cards": []}]

        workspace.settings["catalog_generated"] = True
        workspace.settings["total_products"] = len(products)
        workspace.settings.pop("total_pages", None)

        return workspace

    @classmethod
    def _index_existing_cards(cls, workspace: Workspace) -> dict[str, dict]:
        index: dict[str, dict] = {}
        for page in getattr(workspace, "pages", []) or []:
            for card in page.get("cards", []) or []:
                for token in cls._tokens_for_card(card):
                    index.setdefault(token, card)
        return index

    @classmethod
    def _find_previous_card(cls, card: dict, index: dict[str, dict]) -> dict | None:
        for token in cls._tokens_for_card(card):
            if token in index:
                return index[token]
        return None

    @staticmethod
    def _tokens_for_card(card: dict) -> set[str]:
        tokens: set[str] = set()
        priority_keys = (
            "code",
            "manufacturer_code",
            "internal_code",
            "internal_reference",
            "reference",
            "codigo",
            "codigo_interno",
            "codigo_fabricante",
        )
        for key in priority_keys:
            value = str(card.get(key) or "").upper()
            for part in re.split(r"[/,;\s\-_]+", value):
                compact = re.sub(r"[^A-Z0-9]", "", part)
                if len(compact) >= 3:
                    tokens.add(compact)

        for value in card.values():
            if isinstance(value, str):
                for number in re.findall(r"\d{5,}", value):
                    tokens.add(number)

        return tokens
