from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
import re
import unicodedata

from axion.core.intelligence.suggestion_models import ManualReview, Suggestion, SuggestionAnalysis
from axion.core.workspace.workspace import Workspace
from axion.config.settings import SETTINGS


@dataclass(frozen=True, slots=True)
class _KnowledgeBase:
    aliases: dict[str, str]
    categories: dict[str, str]
    vehicles: set[str]


class SuggestionEngine:
    """Deterministic suggestion engine backed only by the local knowledge base."""

    def __init__(self, knowledge_dir: Path | None = None) -> None:
        self.knowledge_dir = knowledge_dir or self._default_knowledge_dir()

    def analyze(self, workspace: Workspace) -> SuggestionAnalysis:
        kb = self._load_knowledge_base()
        cards = self._collect_cards(workspace)
        suggestions: list[Suggestion] = []
        manual_reviews: list[ManualReview] = []

        for index, card in enumerate(cards, start=1):
            card_suggestions = self._suggest_for_card(index, card, kb)
            suggestions.extend(card_suggestions)
            manual_reviews.extend(self._manual_reviews_for_card(index, card, card_suggestions, kb))

        return SuggestionAnalysis(
            total_products=len(cards),
            suggestions=tuple(suggestions),
            manual_suggestions=len(manual_reviews),
            manual_reviews=tuple(manual_reviews),
        )

    def apply_suggestion(self, workspace: Workspace, suggestion_id: str) -> Suggestion | None:
        analysis = self.analyze(workspace)
        suggestion = next((item for item in analysis.suggestions if item.id == suggestion_id), None)
        if suggestion is None:
            return None
        return self._apply_known_suggestion(workspace, suggestion)

    def apply_group(self, workspace: Workspace, group_id: str) -> tuple[Suggestion, ...]:
        analysis = self.analyze(workspace)
        group = next((item for item in analysis.grouped_suggestions if item.id == group_id), None)
        if group is None:
            return ()
        return self.apply_known_suggestions(workspace, group.suggestions)

    def apply_known_suggestions(
        self,
        workspace: Workspace,
        suggestions: tuple[Suggestion, ...] | list[Suggestion],
    ) -> tuple[Suggestion, ...]:
        applied: list[Suggestion] = []
        for suggestion in suggestions:
            if self._apply_known_suggestion(workspace, suggestion) is not None:
                applied.append(suggestion)
        return tuple(applied)

    def apply_safe_corrections(self, workspace: Workspace) -> tuple[Suggestion, ...]:
        analysis = self.analyze(workspace)
        applied: list[Suggestion] = []
        for suggestion in analysis.suggestions:
            if suggestion.kind != "Alias" or suggestion.confidence != 100 or suggestion.requires_review:
                continue
            if self._apply_known_suggestion(workspace, suggestion) is not None:
                applied.append(suggestion)
        return tuple(applied)

    def _apply_known_suggestion(self, workspace: Workspace, suggestion: Suggestion) -> Suggestion | None:
        card = self._find_card(workspace, suggestion.product_uid, suggestion.product_index)
        if card is None:
            return None
        current = self._display(card.get(suggestion.field)) or "<vazio>"
        if current != suggestion.current_value:
            return None
        card[suggestion.field] = suggestion.apply_value
        return suggestion

    def _suggest_for_card(self, index: int, card: dict, kb: _KnowledgeBase) -> list[Suggestion]:
        suggestions: list[Suggestion] = []
        seen_fields: set[str] = set()

        category_terms = set(kb.categories)
        for field in ("automaker", "vehicle"):
            current = self._display(card.get(field))
            if field == "vehicle" and self._normalize(current) in category_terms:
                continue
            canonical = kb.aliases.get(self._normalize(current), "")
            if canonical and self._normalize(canonical) != self._normalize(current):
                suggestions.append(
                    self._suggestion(
                        index=index,
                        card=card,
                        kind="Alias",
                        field=field,
                        current=current,
                        suggested=canonical,
                        confidence=100,
                        apply_value=canonical,
                        source="aliases.json",
                    )
                )
                seen_fields.add(field)

        category_current = self._display(card.get("category"))
        category_suggestion = self._category_suggestion(category_current, card, kb)
        if category_suggestion and "category" not in seen_fields:
            suggestions.append(
                self._suggestion(
                    index=index,
                    card=card,
                    kind="Categoria",
                    field="category",
                    current=category_current,
                    suggested=category_suggestion,
                    confidence=98,
                    apply_value=category_suggestion,
                    source="categories.json",
                    requires_review=True,
                )
            )

        return suggestions

    def _category_suggestion(self, current: str, card: dict, kb: _KnowledgeBase) -> str:
        normalized_current = self._normalize(current)
        if normalized_current in kb.categories:
            return ""
        for canonical_norm, canonical in kb.categories.items():
            if re.search(rf"\b{re.escape(canonical_norm)}\b", normalized_current):
                return canonical
        description = self._normalize(card.get("description"))
        for canonical_norm, canonical in kb.categories.items():
            if re.search(rf"\b{re.escape(canonical_norm)}\b", description):
                return canonical
        return ""

    def _manual_reviews_for_card(
        self,
        index: int,
        card: dict,
        suggestions: list[Suggestion],
        kb: _KnowledgeBase,
    ) -> list[ManualReview]:
        fields_with_suggestions = {item.field for item in suggestions}
        reviews: list[ManualReview] = []

        vehicle = self._display(card.get("vehicle"))
        if self._normalize(vehicle) in kb.categories and "vehicle" not in fields_with_suggestions:
            reviews.append(
                self._manual_review(
                    index,
                    card,
                    "Manual",
                    "vehicle",
                    vehicle,
                    "Valor reconhecido como categoria local; revisar o veiculo manualmente.",
                )
            )

        category = self._display(card.get("category"))
        category_norm = self._normalize(category)
        if category_norm in kb.vehicles and "category" not in fields_with_suggestions:
            reviews.append(
                self._manual_review(
                    index,
                    card,
                    "Manual",
                    "category",
                    category,
                    "Categoria parece ser veiculo; revisar classificacao do produto.",
                )
            )

        return reviews

    def _manual_review(
        self,
        index: int,
        card: dict,
        kind: str,
        field: str,
        current: str,
        reason: str,
    ) -> ManualReview:
        description = self._display(card.get("description"))
        code = self._display(card.get("code")) or "SEM CODIGO"
        uid = str(card.get("__uid") or f"index:{index}")
        token = self._slug(f"{uid}-{field}-{current}-{reason}")[:52]
        return ManualReview(
            id=f"manual_{token}",
            kind=kind,
            field=field,
            current_value=current or "<vazio>",
            reason=reason,
            product_uid=uid,
            product_index=index,
            code=code,
            product_label=description or f"Produto {index}",
        )

    def _suggestion(
        self,
        *,
        index: int,
        card: dict,
        kind: str,
        field: str,
        current: str,
        suggested: str,
        confidence: int,
        apply_value: str,
        source: str,
        requires_review: bool = False,
    ) -> Suggestion:
        uid = str(card.get("__uid") or f"index:{index}")
        code = self._display(card.get("code")) or "SEM CODIGO"
        token = self._slug(f"{uid}-{field}-{current}-{suggested}")[:52]
        return Suggestion(
            id=f"sug_{token}",
            kind=kind,
            field=field,
            current_value=current or "<vazio>",
            suggested_value=suggested,
            confidence=confidence,
            product_uid=uid,
            product_index=index,
            code=code,
            apply_value=apply_value,
            source=source,
            requires_review=requires_review,
        )

    def _canonical_vehicle(self, card: dict, kb: _KnowledgeBase) -> str:
        vehicle = self._display(card.get("vehicle"))
        return kb.aliases.get(self._normalize(vehicle), vehicle)

    def _load_knowledge_base(self) -> _KnowledgeBase:
        aliases = {
            self._normalize(alias): self._display(canonical).upper()
            for alias, canonical in self._read_json("aliases.json", {}).items()
        }
        categories = {
            self._normalize(item): self._display(item).upper()
            for item in self._read_json("categories.json", [])
        }
        vehicles: set[str] = set()
        raw_vehicles = self._read_json("vehicles.json", {})
        if isinstance(raw_vehicles, dict):
            for automaker, models in raw_vehicles.items():
                vehicles.add(self._normalize(automaker))
                if isinstance(models, list):
                    for model in models:
                        vehicles.add(self._normalize(model))
        for alias, canonical in aliases.items():
            vehicles.add(alias)
            vehicles.add(self._normalize(canonical))
        return _KnowledgeBase(aliases=aliases, categories=categories, vehicles=vehicles)

    def _read_json(self, name: str, fallback):
        path = self.knowledge_dir / name
        if not path.exists():
            return fallback
        return json.loads(path.read_text(encoding="utf-8"))

    @staticmethod
    def _collect_cards(workspace: Workspace) -> list[dict]:
        cards: list[dict] = []
        seen: set[int] = set()
        for page in workspace.pages:
            for card in page.get("cards", []):
                if id(card) in seen:
                    continue
                seen.add(id(card))
                cards.append(card)
        return cards

    @staticmethod
    def _find_card(workspace: Workspace, product_uid: str, product_index: int) -> dict | None:
        cards = SuggestionEngine._collect_cards(workspace)
        for card in cards:
            if str(card.get("__uid") or "") == product_uid:
                return card
        if product_uid.startswith("index:") and 1 <= product_index <= len(cards):
            return cards[product_index - 1]
        return None

    @staticmethod
    def _display(value: object) -> str:
        return str(value or "").strip()

    @staticmethod
    def _normalize(value: object) -> str:
        text = str(value or "").strip().upper()
        text = unicodedata.normalize("NFKD", text)
        text = "".join(ch for ch in text if not unicodedata.combining(ch))
        text = re.sub(r"\s+", " ", text)
        return text

    @classmethod
    def _vehicle_group_tokens(cls, value: object) -> set[str]:
        text = cls._normalize(value)
        if not text:
            return set()
        tokens = {text}
        for part in re.split(r"\s*/\s*|\s+\+\s+|\s+OU\s+", text):
            part = part.strip()
            if part:
                tokens.add(part)
                tokens.add(part.replace(" ", ""))
        tokens.add(text.replace(" ", ""))
        return tokens

    @staticmethod
    def _slug(value: str) -> str:
        text = SuggestionEngine._normalize(value).lower()
        text = re.sub(r"[^a-z0-9]+", "_", text)
        return text.strip("_") or "item"

    @staticmethod
    def _default_knowledge_dir() -> Path:
        return SETTINGS.default_knowledge_dir
