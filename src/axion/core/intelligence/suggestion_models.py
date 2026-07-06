from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Suggestion:
    id: str
    kind: str
    field: str
    current_value: str
    suggested_value: str
    confidence: int
    product_uid: str
    product_index: int
    code: str
    apply_value: str
    source: str
    requires_review: bool = False

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "kind": self.kind,
            "field": self.field,
            "current_value": self.current_value,
            "suggested_value": self.suggested_value,
            "confidence": self.confidence,
            "product_uid": self.product_uid,
            "product_index": self.product_index,
            "code": self.code,
            "apply_value": self.apply_value,
            "source": self.source,
            "requires_review": self.requires_review,
        }


@dataclass(frozen=True, slots=True)
class ManualReview:
    id: str
    kind: str
    field: str
    current_value: str
    reason: str
    product_uid: str
    product_index: int
    code: str
    product_label: str

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "kind": self.kind,
            "field": self.field,
            "current_value": self.current_value,
            "reason": self.reason,
            "product_uid": self.product_uid,
            "product_index": self.product_index,
            "code": self.code,
            "product_label": self.product_label,
        }


@dataclass(frozen=True, slots=True)
class SuggestionGroup:
    id: str
    kind: str
    field: str
    current_value: str
    suggested_value: str
    confidence: int
    apply_value: str
    source: str
    suggestions: tuple[Suggestion, ...]
    requires_review: bool = False

    @property
    def affected_count(self) -> int:
        return len(self.suggestions)

    @property
    def codes(self) -> tuple[str, ...]:
        return tuple(item.code for item in self.suggestions)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "kind": self.kind,
            "field": self.field,
            "current_value": self.current_value,
            "suggested_value": self.suggested_value,
            "confidence": self.confidence,
            "apply_value": self.apply_value,
            "source": self.source,
            "affected_count": self.affected_count,
            "codes": list(self.codes),
            "requires_review": self.requires_review,
            "suggestions": [item.to_dict() for item in self.suggestions],
        }


@dataclass(frozen=True, slots=True)
class SuggestionAnalysis:
    total_products: int
    suggestions: tuple[Suggestion, ...]
    manual_suggestions: int
    manual_reviews: tuple[ManualReview, ...] = ()

    @property
    def automatic_suggestions(self) -> int:
        return sum(1 for item in self.suggestions if not item.requires_review)

    @property
    def review_suggestions(self) -> int:
        return sum(1 for item in self.suggestions if item.requires_review)

    @property
    def estimated_minutes_saved(self) -> int:
        return len(self.suggestions) * 2

    @property
    def safe_corrections_available(self) -> int:
        return sum(
            1
            for item in self.suggestions
            if item.kind == "Alias" and item.confidence == 100 and not item.requires_review
        )

    @property
    def grouped_suggestions(self) -> tuple[SuggestionGroup, ...]:
        groups: dict[tuple[str, str, str, str, str, str, int], list[Suggestion]] = {}
        for item in self.suggestions:
            key = (
                item.kind,
                item.field,
                item.current_value,
                item.suggested_value,
                item.apply_value,
                item.source,
                item.confidence,
            )
            groups.setdefault(key, []).append(item)

        result: list[SuggestionGroup] = []
        for key, suggestions in groups.items():
            kind, field, current_value, suggested_value, apply_value, source, confidence = key
            group_id = SuggestionAnalysis.group_id_for(
                kind=kind,
                field=field,
                current_value=current_value,
                suggested_value=suggested_value,
                apply_value=apply_value,
                source=source,
                confidence=confidence,
            )
            result.append(
                SuggestionGroup(
                    id=group_id,
                    kind=kind,
                    field=field,
                    current_value=current_value,
                    suggested_value=suggested_value,
                    confidence=confidence,
                    apply_value=apply_value,
                    source=source,
                    suggestions=tuple(suggestions),
                    requires_review=any(item.requires_review for item in suggestions),
                )
            )
        return tuple(
            sorted(
                result,
                key=lambda group: (
                    group.kind,
                    group.field,
                    group.current_value,
                    group.suggested_value,
                ),
            )
        )

    @staticmethod
    def group_id_for(
        *,
        kind: str,
        field: str,
        current_value: str,
        suggested_value: str,
        apply_value: str,
        source: str,
        confidence: int,
    ) -> str:
        text = f"{kind}|{field}|{current_value}|{suggested_value}|{apply_value}|{source}|{confidence}".lower()
        slug = "".join(ch if ch.isalnum() else "_" for ch in text)
        while "__" in slug:
            slug = slug.replace("__", "_")
        return f"group_{slug.strip('_')[:72] or 'item'}"

    def to_dict(self) -> dict:
        return {
            "total_products": self.total_products,
            "automatic_suggestions": self.automatic_suggestions,
            "review_suggestions": self.review_suggestions,
            "manual_suggestions": self.manual_suggestions,
            "manual_reviews": [item.to_dict() for item in self.manual_reviews],
            "safe_corrections_available": self.safe_corrections_available,
            "estimated_minutes_saved": self.estimated_minutes_saved,
            "grouped_suggestions": [item.to_dict() for item in self.grouped_suggestions],
            "suggestions": [item.to_dict() for item in self.suggestions],
        }
