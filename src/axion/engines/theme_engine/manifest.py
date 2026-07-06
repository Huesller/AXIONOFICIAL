from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class ThemeManifest:
    """Declarative contract for AXION catalog themes.

    The manifest is intentionally small and compatible with the existing
    DesignRegistry API. It lets new premium themes be added without touching
    PDF, preview, renderer or editor internals.
    """

    id: str
    name: str
    version: str = "1.0"
    category: str = "premium"
    description: str = ""
    client: dict[str, Any] = field(default_factory=dict)
    pdf: dict[str, Any] = field(default_factory=dict)
    aliases: tuple[str, ...] = ()

    def validate(self) -> None:
        required = ("primary", "secondary", "paper", "text", "muted", "soft", "header", "footer")
        missing_client = [key for key in required if key not in self.client]
        if missing_client:
            raise ValueError(f"Theme {self.name!r} has missing client tokens: {', '.join(missing_client)}")

        required_pdf = (
            "header",
            "sidebar",
            "card",
            "index",
            "columns",
            "card_h",
            "gap_x",
            "gap_y",
            "primary",
            "secondary",
            "paper",
            "background",
            "text",
            "muted",
            "soft",
            "danger",
            "heading",
            "sidebar_pos",
        )
        missing_pdf = [key for key in required_pdf if key not in self.pdf]
        if missing_pdf:
            raise ValueError(f"Theme {self.name!r} has missing PDF tokens: {', '.join(missing_pdf)}")

        columns = int(self.pdf.get("columns", 0) or 0)
        if not 2 <= columns <= 6:
            raise ValueError(f"Theme {self.name!r} must define columns between 2 and 6")

    def client_payload(self) -> dict[str, Any]:
        self.validate()
        return dict(self.client)

    def pdf_payload(self) -> dict[str, Any]:
        self.validate()
        return dict(self.pdf)
