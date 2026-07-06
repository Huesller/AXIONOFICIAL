from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class ThemeTokens:
    name: str
    primary: str
    secondary: str
    paper: str = "#F5F5F5"
    background: str = "#020304"
    text: str = "#111827"
    muted: str = "#64748B"
    soft: str = "#E5E7EB"
    danger: str = "#E30613"
    header_text: str = "Catalogo comercial"
    footer_text: str = "Organize. Transforme. Publique."


@dataclass(frozen=True, slots=True)
class PageMetrics:
    width: int = 1654
    height: int = 2339
    margin: int = 96
    header_height: int = 160
    footer_height: int = 104
    content_top_gap: int = 26
    content_bottom_gap: int = 38
    sheet_margin: int = 42
    sheet_radius: int = 16
    sheet_shadow_dx: int = 8
    sheet_shadow_dy: int = 12

    @property
    def size(self) -> tuple[int, int]:
        return self.width, self.height

    @property
    def content_top(self) -> int:
        return self.header_height + self.content_top_gap

    @property
    def content_bottom(self) -> int:
        return self.height - self.footer_height - self.content_bottom_gap

    @property
    def content_left(self) -> int:
        return self.margin

    @property
    def content_right(self) -> int:
        return self.width - self.margin

    @property
    def sheet_box(self) -> tuple[int, int, int, int]:
        inset = self.sheet_margin
        return inset, inset, self.width - inset, self.height - inset


@dataclass(frozen=True, slots=True)
class ProductCardMetrics:
    columns: int
    card_height: int
    gap_x: int
    gap_y: int
    heading_height: int = 48
    heading_gap: int = 10
    block_gap: int = 20
    section_header_height: int = 0

    def rows_for(self, card_count: int) -> int:
        if card_count <= 0:
            return 0
        return (card_count + self.columns - 1) // self.columns

    def block_height(self, card_count: int) -> int:
        rows = self.rows_for(card_count)
        if rows == 0:
            return 0
        cards_height = rows * self.card_height + max(0, rows - 1) * self.gap_y
        return self.heading_height + self.heading_gap + cards_height + self.block_gap


@dataclass(frozen=True, slots=True)
class HeaderFooterMetrics:
    sidebar_width: int
    sidebar_position: str
    logo_width: int = 380
    footer_line_offset: int = 14


@dataclass(frozen=True, slots=True)
class PremiumSurfaceTokens:
    page_background: str = "#E9EEF5"
    sheet: str = "#FFFFFF"
    sheet_border: str = "#DCE4EF"
    sheet_shadow: str = "#C8D2DF"
    surface: str = "#FFFFFF"
    surface_alt: str = "#F8FAFC"
    border: str = "#D8E0EA"
    border_soft: str = "#E7EDF5"
    shadow: str = "#D6DFEA"
    shadow_strong: str = "#C5D0DE"
    ink: str = "#0F172A"
    ink_muted: str = "#64748B"
    rule: str = "#E2E8F0"


@dataclass(frozen=True, slots=True)
class PremiumTypography:
    brand_max: int = 28
    brand_min: int = 18
    title_max: int = 34
    title_min: int = 22
    subtitle_max: int = 13
    section_max: int = 24
    section_min: int = 15
    hero_brand_max: int = 18
    hero_title_max: int = 32
    card_title_max: int = 16
    card_title_min: int = 10
    card_line_height: int = 14
    code_line_height: int = 17
    meta_line_height: int = 12


@dataclass(frozen=True, slots=True)
class PremiumLayoutTokens:
    grid_width_trim: int = 0
    header_y: int = 54
    header_rule_height: int = 5
    card_radius: int = 7
    card_shadow_dx: int = 3
    card_shadow_dy: int = 4
    card_bar_width: int = 4
    card_padding_x: int = 14
    card_padding_top: int = 11
    image_radius: int = 8
    hero_radius: int = 12
    hero_shadow_dx: int = 4
    hero_shadow_dy: int = 5
    footer_rule_height: int = 2


@dataclass(frozen=True, slots=True)
class PremiumVisualSystem:
    surface: PremiumSurfaceTokens = field(default_factory=PremiumSurfaceTokens)
    typography: PremiumTypography = field(default_factory=PremiumTypography)
    layout: PremiumLayoutTokens = field(default_factory=PremiumLayoutTokens)


@dataclass(frozen=True, slots=True)
class LayoutContext:
    document_title: str
    section: str
    settings: dict[str, Any]
    tokens: ThemeTokens
    page: PageMetrics
    cards: ProductCardMetrics
    header_footer: HeaderFooterMetrics
    visual: PremiumVisualSystem = field(default_factory=PremiumVisualSystem)
    style: dict[str, Any] = field(default_factory=dict)
