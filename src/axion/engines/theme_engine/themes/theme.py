from __future__ import annotations

from dataclasses import dataclass

from axion.engines.theme_engine.design.registry import DESIGN_REGISTRY


@dataclass(slots=True)
class Theme:
    name: str = "AXION Premium"
    primary_color: str = "#0A84FF"
    background_color: str = "#0B1220"
    panel_color: str = "#0F172A"
    text_color: str = "#F8FAFC"

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "primary_color": self.primary_color,
            "background_color": self.background_color,
            "panel_color": self.panel_color,
            "text_color": self.text_color,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Theme":
        requested_name = str(data.get("name") or "")
        tokens = DESIGN_REGISTRY.get_client_theme(requested_name)
        name = (
            requested_name
            if requested_name in DESIGN_REGISTRY.client_theme_names()
            else tokens.name
        )
        return cls(
            name=name,
            primary_color=data.get("primary_color", tokens.primary),
            background_color=data.get("background_color", tokens.secondary),
            panel_color=data.get("panel_color", "#111111"),
            text_color=data.get("text_color", "#F5F5F5"),
        )

    @classmethod
    def from_registry(cls, name: str) -> "Theme":
        tokens = DESIGN_REGISTRY.get_client_theme(name)
        return cls(
            name=tokens.name,
            primary_color=tokens.primary,
            background_color=tokens.secondary,
        )
