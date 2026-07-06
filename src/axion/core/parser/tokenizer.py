from __future__ import annotations

import re
import unicodedata


TOKEN_RE = re.compile(r"[A-Z0-9]+")


def normalize_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", str(value or ""))
    ascii_text = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return ascii_text.upper()


def tokenize(value: str) -> tuple[str, ...]:
    return tuple(TOKEN_RE.findall(normalize_text(value)))


def phrase_key(value: str) -> str:
    return " ".join(tokenize(value))


def contains_phrase(tokens: tuple[str, ...], phrase: tuple[str, ...]) -> int | None:
    if not phrase or len(phrase) > len(tokens):
        return None
    last_start = len(tokens) - len(phrase)
    for start in range(last_start + 1):
        if tokens[start:start + len(phrase)] == phrase:
            return start
    return None
