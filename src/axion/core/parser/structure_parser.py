from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Iterable

from axion.core.parser.parser_models import ParsedStructure
from axion.core.parser.tokenizer import contains_phrase, phrase_key, tokenize
from axion.config.settings import SETTINGS


YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\s*(?:A|ATE|AT[EÉ]|-|/)\s*(19\d{2}|20\d{2})\b", re.IGNORECASE)
SINGLE_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")
SHORT_YEAR_RE = re.compile(r"\b(\d{2})\s*(?:A|ATE|AT[EÉ]|-|/)\s*(\d{2})\b", re.IGNORECASE)

SUBTYPE_RULES: dict[str, str] = {
    "CANTO": "LANTERNA",
}

MODIFIER_CATEGORY_INFERENCE: dict[str, str] = {
    "CROMADA": "MOLDURA",
    "CROMADO": "MOLDURA",
}


class StructureParser:
    """Parser determinístico da AXION Intelligence."""

    def __init__(self, knowledge_dir: Path | None = None) -> None:
        self.knowledge_dir = knowledge_dir or SETTINGS.default_knowledge_dir
        self.part_terms = self._load_list("part_terms.json")
        self.modifier_terms = self._load_list("modifier_terms.json")
        self.noise_terms = set(self._load_list("noise_terms.json"))
        self.vehicle_aliases = self._load_mapping("vehicle_aliases.json")
        self.part_aliases = self._load_mapping("part_aliases.json")
        self.modifier_aliases = self._load_mapping("modifier_aliases.json")
        self.generations = self._load_generations()
        self.vehicle_index = self._load_vehicle_index()

    def parse(self, description: str) -> ParsedStructure:
        raw_tokens = tokenize(description)
        tokens = tuple(token for token in raw_tokens if token not in self.noise_terms)

        category = self._match_first(tokens, self._part_candidates())
        vehicle, automaker = self._match_vehicle(tokens)
        year_group = self._match_year_group(description, vehicle)
        modifiers = self._match_all(raw_tokens, self._modifier_candidates(), exclude={category} if category else set())

        subtype = self._detect_subtype(modifiers)
        category_was_inferred = False

        if subtype:
            modifiers = [modifier for modifier in modifiers if modifier != subtype]
            if category is None:
                category = SUBTYPE_RULES[subtype]
                category_was_inferred = True

        if category is None:
            inferred_category = self._infer_category_from_modifiers(modifiers)
            if inferred_category:
                category = inferred_category
                category_was_inferred = True

        unknown_tokens = self._unknown_tokens(
            tokens=tokens,
            category=category,
            vehicle=vehicle,
            year_group=year_group,
            modifiers=modifiers,
            subtype=subtype,
        )

        return ParsedStructure(
            automaker=automaker,
            vehicle=vehicle,
            year_group=year_group,
            category=category,
            subtype=subtype,
            modifiers=tuple(modifiers),
            unknown_tokens=tuple(unknown_tokens),
            confidence=self._confidence(
                category=category,
                vehicle=vehicle,
                year_group=year_group,
                modifiers=modifiers,
                subtype=subtype,
                unknown_tokens=unknown_tokens,
                category_was_inferred=category_was_inferred,
            ),
        )

    def _load_list(self, name: str) -> tuple[str, ...]:
        data = self._load_json(name)
        if not isinstance(data, list):
            raise ValueError(f"{name} deve conter uma lista.")
        return tuple(str(item).strip().upper() for item in data if str(item).strip())

    def _load_mapping(self, name: str) -> dict[str, str]:
        data = self._load_json(name)
        if not isinstance(data, dict):
            raise ValueError(f"{name} deve conter um objeto JSON.")
        return {str(key).strip().upper(): str(value).strip().upper() for key, value in data.items() if str(key).strip()}

    def _load_generations(self) -> dict[str, dict[str, tuple[str, ...]]]:
        data = self._load_json("generations.json")
        if not isinstance(data, dict):
            return {}
        generations: dict[str, dict[str, tuple[str, ...]]] = {}
        for vehicle, groups in data.items():
            if not isinstance(groups, dict):
                continue
            normalized_groups: dict[str, tuple[str, ...]] = {}
            for group, aliases in groups.items():
                if isinstance(aliases, list):
                    normalized_groups[self._normalize_year_text(str(group))] = tuple(
                        self._normalize_year_text(str(alias)) for alias in aliases
                    )
            generations[str(vehicle).strip().upper()] = normalized_groups
        return generations

    def _load_json(self, name: str):
        path = self.knowledge_dir / name
        return json.loads(path.read_text(encoding="utf-8"))

    def _load_vehicle_index(self) -> dict[str, tuple[str, str | None]]:
        data = self._load_json("vehicles.json")
        if not isinstance(data, dict):
            raise ValueError("vehicles.json deve conter um objeto JSON.")
        index: dict[str, tuple[str, str | None]] = {}
        for automaker, vehicles in data.items():
            if not isinstance(vehicles, list):
                continue
            for vehicle in vehicles:
                for canonical in self._expand_vehicle_name(str(vehicle)):
                    key = phrase_key(canonical)
                    if key:
                        index[key] = (canonical.upper(), str(automaker).upper())
        for alias, canonical in self.vehicle_aliases.items():
            canonical_key = phrase_key(canonical)
            automaker = index.get(canonical_key, (canonical, None))[1]
            index[phrase_key(alias)] = (canonical, automaker)
        return index

    @staticmethod
    def _expand_vehicle_name(value: str) -> Iterable[str]:
        raw = str(value).strip().upper()
        if "/" not in raw:
            yield raw
            return
        for part in raw.split("/"):
            cleaned = part.strip()
            if cleaned:
                yield cleaned

    def _part_candidates(self) -> list[tuple[tuple[str, ...], str]]:
        return self._candidate_list(self.part_aliases, self.part_terms)

    def _modifier_candidates(self) -> list[tuple[tuple[str, ...], str]]:
        return self._candidate_list(self.modifier_aliases, self.modifier_terms)

    def _candidate_list(self, aliases: dict[str, str], terms: tuple[str, ...]) -> list[tuple[tuple[str, ...], str]]:
        candidates: list[tuple[tuple[str, ...], str]] = []
        for alias, canonical in aliases.items():
            candidates.append((tokenize(alias), canonical))
        for term in terms:
            candidates.append((tokenize(term), term))
        return sorted(candidates, key=lambda item: len(item[0]), reverse=True)

    def _match_first(self, tokens: tuple[str, ...], candidates: list[tuple[tuple[str, ...], str]]) -> str | None:
        matches: list[tuple[int, int, str]] = []
        for phrase, canonical in candidates:
            start = contains_phrase(tokens, phrase)
            if start is not None:
                matches.append((start, -len(phrase), canonical))
        if not matches:
            return None
        matches.sort()
        return matches[0][2]

    def _match_all(
        self,
        tokens: tuple[str, ...],
        candidates: list[tuple[tuple[str, ...], str]],
        exclude: set[str],
    ) -> list[str]:
        matches: list[tuple[int, int, str]] = []
        occupied: set[int] = set()
        for phrase, canonical in candidates:
            if canonical in exclude:
                continue
            start = contains_phrase(tokens, phrase)
            if start is None:
                continue
            span = set(range(start, start + len(phrase)))
            if span.intersection(occupied):
                continue
            occupied.update(span)
            matches.append((start, -len(phrase), canonical))
        matches.sort()
        modifiers: list[str] = []
        for _, _, modifier in matches:
            if modifier not in modifiers:
                modifiers.append(modifier)
        return modifiers

    def _match_vehicle(self, tokens: tuple[str, ...]) -> tuple[str | None, str | None]:
        candidates: list[tuple[int, int, str, str | None]] = []
        for key, (vehicle, automaker) in self.vehicle_index.items():
            phrase = tuple(key.split())
            start = contains_phrase(tokens, phrase)
            if start is not None:
                candidates.append((start, -len(phrase), vehicle, automaker))
        if not candidates:
            return None, None
        candidates.sort()
        _, _, vehicle, automaker = candidates[0]
        return vehicle, automaker

    def _match_year_group(self, description: str, vehicle: str | None) -> str | None:
        normalized = " ".join(tokenize(description))
        range_match = YEAR_RE.search(normalized)
        if range_match:
            raw_group = f"{range_match.group(1)} A {range_match.group(2)}"
            return self._canonical_year_group(vehicle, raw_group)

        short_match = SHORT_YEAR_RE.search(normalized)
        if short_match:
            start = self._expand_short_year(short_match.group(1))
            end = self._expand_short_year(short_match.group(2))
            raw_group = f"{start} A {end}"
            return self._canonical_year_group(vehicle, raw_group)

        single_match = SINGLE_YEAR_RE.search(normalized)
        if single_match:
            return self._canonical_year_group(vehicle, single_match.group(1))
        return None

    def _canonical_year_group(self, vehicle: str | None, raw_group: str) -> str:
        normalized_raw = self._normalize_year_text(raw_group)
        if not vehicle:
            return normalized_raw

        vehicle_groups = self.generations.get(str(vehicle).strip().upper(), {})
        if not vehicle_groups:
            return normalized_raw

        for canonical, aliases in vehicle_groups.items():
            if normalized_raw == canonical or normalized_raw in aliases:
                return canonical

        raw_range = self._year_bounds(normalized_raw)
        if raw_range is None:
            return normalized_raw

        raw_start, raw_end = raw_range
        candidates: list[tuple[int, int, str]] = []
        for canonical in vehicle_groups:
            group_range = self._year_bounds(canonical)
            if group_range is None:
                continue
            group_start, group_end = group_range
            if group_start <= raw_start and raw_end <= group_end:
                candidates.append((group_end - group_start, -group_start, canonical))

        if not candidates:
            return normalized_raw
        candidates.sort()
        return candidates[0][2]

    @classmethod
    def _normalize_year_text(cls, value: str) -> str:
        text = " ".join(tokenize(value))
        range_match = YEAR_RE.search(text)
        if range_match:
            return f"{range_match.group(1)} A {range_match.group(2)}"
        short_match = SHORT_YEAR_RE.search(text)
        if short_match:
            return f"{cls._expand_short_year(short_match.group(1))} A {cls._expand_short_year(short_match.group(2))}"
        single_match = SINGLE_YEAR_RE.search(text)
        if single_match:
            return single_match.group(1)
        return text.strip().upper()

    @staticmethod
    def _expand_short_year(value: str) -> int:
        year = int(value)
        return 2000 + year if year <= 29 else 1900 + year

    @staticmethod
    def _year_bounds(value: str) -> tuple[int, int] | None:
        years = [int(year) for year in re.findall(r"(?:19|20)\d{2}", value)]
        if len(years) >= 2:
            return min(years[0], years[1]), max(years[0], years[1])
        if len(years) == 1:
            return years[0], years[0]
        return None

    @staticmethod
    def _detect_subtype(modifiers: list[str]) -> str | None:
        for modifier in modifiers:
            if modifier in SUBTYPE_RULES:
                return modifier
        return None

    @staticmethod
    def _infer_category_from_modifiers(modifiers: list[str]) -> str | None:
        for modifier in modifiers:
            category = MODIFIER_CATEGORY_INFERENCE.get(modifier)
            if category:
                return category
        return None

    def _unknown_tokens(
        self,
        tokens: tuple[str, ...],
        category: str | None,
        vehicle: str | None,
        year_group: str | None,
        modifiers: list[str],
        subtype: str | None,
    ) -> list[str]:
        known_tokens: set[str] = set(self.noise_terms)
        known_tokens.update({"A", "ATE", "ATÉ"})

        for value in [category, vehicle, year_group, subtype, *modifiers]:
            if value:
                known_tokens.update(tokenize(value))

        for alias, canonical in self.part_aliases.items():
            if canonical == category:
                known_tokens.update(tokenize(alias))

        for alias, canonical in self.modifier_aliases.items():
            if canonical in modifiers:
                known_tokens.update(tokenize(alias))

        if vehicle:
            for alias, canonical in self.vehicle_aliases.items():
                if canonical == vehicle:
                    known_tokens.update(tokenize(alias))

        unknown: list[str] = []
        for token in tokens:
            if token in known_tokens:
                continue
            if token.isdigit() and len(token) == 4:
                continue
            if token not in unknown:
                unknown.append(token)
        return unknown

    @staticmethod
    def _confidence(
        category: str | None,
        vehicle: str | None,
        year_group: str | None,
        modifiers: list[str],
        subtype: str | None,
        unknown_tokens: list[str],
        category_was_inferred: bool,
    ) -> int:
        score = 0
        if category:
            score += 30
        if vehicle:
            score += 35
        if year_group:
            score += 20
        if modifiers:
            score += 10
        if subtype:
            score += 5
        if category_was_inferred:
            score -= 15
        score -= min(len(unknown_tokens) * 5, 25)
        return max(0, min(score, 100))
