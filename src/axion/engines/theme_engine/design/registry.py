from __future__ import annotations

from copy import deepcopy

from axion.engines.theme_engine.runtime import ThemeRuntime
from axion.engines.theme_engine.themes.builtin import BUILTIN_THEME_MANIFESTS
from axion.engines.theme_engine.design.models import (
    HeaderFooterMetrics,
    LayoutContext,
    PageMetrics,
    PremiumVisualSystem,
    ProductCardMetrics,
    ThemeTokens,
)


class DesignRegistry:
    DEFAULT_CLIENT_THEME = "AXION Premium"
    DEFAULT_PDF_THEME = "AXION Premium"

    _THEME_RUNTIME = ThemeRuntime.from_iterable(BUILTIN_THEME_MANIFESTS)
    OFFICIAL_THEME_NAMES = _THEME_RUNTIME.names
    _CLIENT_THEMES = _THEME_RUNTIME.client_themes
    _PDF_THEMES = _THEME_RUNTIME.pdf_themes

    _CLIENT_ALIASES: dict[str, str] = {
        **_THEME_RUNTIME.aliases,
        "Editorial": "Classic Pro",
        "Editorial Premium": "Classic Pro",
        "Luxury": "Minimal Luxury",
        "Dark": "Executive Dark",
        "Minimal": "Minimal Luxury",
        "Premium": "AXION Premium",
        "Atual": "AXION Premium",
        "current_behavior": "AXION Premium",
    }

    _PDF_ALIASES: dict[str, str] = {
        **_THEME_RUNTIME.aliases,
        "Editorial": "Classic Pro",
        "Editorial Premium": "Classic Pro",
        "Luxury": "Minimal Luxury",
        "Dark": "Executive Dark",
        "Minimal": "Minimal Luxury",
        "Premium": "AXION Premium",
        "Performance": "Performance Red",
        "Magazine": "Catalog Magazine",
        "Motorsport": "Performance Red",
        "current_behavior": "AXION Premium",
    }

    _AUTOMAKER_COLORS = {
        "VOLKSWAGEN": "#0057B8",
        "VW": "#0057B8",
        "FORD": "#003478",
        "CHEVROLET": "#C1121F",
        "GM": "#C1121F",
        "GM / CHEVROLET": "#C1121F",
        "FIAT": "#8A1538",
        "TOYOTA": "#6B7280",
        "HONDA": "#E40521",
        "CITROEN": "#00A6D6",
        "CITROËN": "#00A6D6",
        "PEUGEOT": "#004B93",
        "BMW": "#009ADA",
        "MERCEDES": "#111827",
        "MERCEDES-BENZ": "#111827",
        "AUDI": "#9B1C31",
        "RENAULT": "#F5C400",
        "HYUNDAI": "#002C5F",
        "JEEP": "#556B2F",
        "MITSUBISHI": "#D71920",
        "NISSAN": "#5B6770",
        "KIA": "#BB162B",
        "DODGE": "#EF4444",
        "SSANGYONG": "#7C3AED",
        "SCANIA": "#0F766E",
        "SEAT": "#F97316",
        "IVECO": "#0EA5E9",
        "LAND ROVER": "#14532D",
        "TYC": "#475569",
        "FEITO": "#334155",
    }

    _FALLBACK_COLORS = (
        "#0057B8",
        "#C1121F",
        "#F5C400",
        "#004B93",
        "#E40521",
        "#00A6D6",
        "#002C5F",
        "#7C2D12",
        "#0F766E",
        "#7C3AED",
        "#F97316",
        "#64748B",
        "#DB2777",
        "#14B8A6",
        "#A16207",
        "#4338CA",
        "#DC2626",
        "#0369A1",
    )

    def client_theme_names(self) -> tuple[str, ...]:
        return self.OFFICIAL_THEME_NAMES

    def pdf_theme_names(self) -> tuple[str, ...]:
        return self.OFFICIAL_THEME_NAMES

    def get_client_theme(self, name: str | None) -> ThemeTokens:
        key = self._resolve_theme_name(name, self._CLIENT_ALIASES, self._CLIENT_THEMES, self.DEFAULT_CLIENT_THEME)
        data = self._CLIENT_THEMES[key]
        return ThemeTokens(
            name=key,
            primary=data["primary"],
            secondary=data["secondary"],
            paper=str(data.get("paper") or "#F5F5F5"),
            text=str(data.get("text") or "#111827"),
            muted=str(data.get("muted") or "#64748B"),
            soft=str(data.get("soft") or "#E5E7EB"),
            header_text=data["header"],
            footer_text=data["footer"],
        )

    def get_pdf_theme(self, name: str | None) -> dict:
        key = self.resolve_pdf_theme_name(name)
        theme = deepcopy(self._PDF_THEMES[key])
        theme["name"] = key
        return theme

    def resolve_pdf_theme_name(self, name: str | None) -> str:
        return self._resolve_theme_name(name, self._PDF_ALIASES, self._PDF_THEMES, self.DEFAULT_PDF_THEME)

    @staticmethod
    def _resolve_theme_name(name: str | None, aliases: dict[str, str], themes: dict[str, dict], default: str) -> str:
        raw = str(name or "").strip()
        if raw in themes:
            return raw
        if raw in aliases:
            return aliases[raw]
        normalized = raw.casefold()
        for key in themes:
            if key.casefold() == normalized:
                return key
        for legacy, target in aliases.items():
            if legacy.casefold() == normalized:
                return target
        return default

    def card_metrics(self, theme_name: str | None, columns: int) -> ProductCardMetrics:
        style = self.get_pdf_theme(theme_name)

        columns = self._safe_catalog_columns(columns or style.get("columns", 4) or 4)
        gap_x, gap_y, card_height = self._responsive_grid_metrics(
            columns,
            int(style.get("gap_x", 18) or 18),
            int(style.get("gap_y", 14) or 14),
            int(style.get("card_h", 300) or 300),
        )

        return ProductCardMetrics(
            columns=columns,
            card_height=card_height,
            gap_x=gap_x,
            gap_y=gap_y,
        )

    @staticmethod
    def _safe_catalog_columns(value: int, allow_single: bool = False) -> int:
        minimum = 1 if allow_single else 2
        try:
            requested = int(value)
        except (TypeError, ValueError):
            requested = 3
        return max(minimum, min(6, requested))

    @staticmethod
    def _responsive_grid_metrics(
        columns: int,
        base_gap_x: int,
        base_gap_y: int,
        base_card_height: int,
    ) -> tuple[int, int, int]:
        columns = max(2, min(6, int(columns or 3)))
        column_scale = (3 / columns) ** 0.38
        gap_scale = (3 / columns) ** 0.72
        gap_x = max(10, int(round(base_gap_x * gap_scale)))
        gap_y = max(10, int(round(base_gap_y * gap_scale)))
        card_height = max(204, int(round(base_card_height * column_scale)))
        return gap_x, gap_y, card_height

    @staticmethod
    def _responsive_hero_height(columns: int, base_height: int, has_media: bool) -> int:
        columns = max(2, min(6, int(columns or 3)))
        if not has_media:
            return base_height
        return max(232, min(312, int(round(base_height * ((3 / columns) ** 0.18)))))

    def header_footer_metrics(self, theme_name: str | None) -> HeaderFooterMetrics:
        style = self.get_pdf_theme(theme_name)
        sidebar = style["sidebar"]
        if sidebar == "none":
            width = 0
        elif sidebar in {"thin-right", "thin-left"}:
            width = 34
        elif sidebar == "industrial-left":
            width = 46
        elif sidebar in {"editorial-right", "vertical-right"}:
            width = 68
        else:
            width = 58
        return HeaderFooterMetrics(
            sidebar_width=width,
            sidebar_position=str(style["sidebar_pos"]),
        )

    def layout_context(
        self,
        document_title: str,
        section: str,
        settings: dict | None,
        columns: int,
    ) -> LayoutContext:
        values = dict(settings or {})
        client = self.get_client_theme(values.get("client_theme"))
        theme_name = self.resolve_pdf_theme_name(values.get("pdf_theme"))
        style = self.get_pdf_theme(theme_name)
        tokens = ThemeTokens(
            name=str(style.get("name") or theme_name or client.name),
            primary=str(style.get("primary") or values.get("client_primary_color") or client.primary),
            secondary=str(style.get("secondary") or values.get("client_secondary_color") or client.secondary),
            paper=str(style.get("paper") or style.get("bg") or client.paper),
            background=str(style.get("background") or client.background),
            text=str(style.get("text") or client.text),
            muted=str(style.get("muted") or client.muted),
            soft=str(style.get("soft") or client.soft),
            danger=str(style.get("danger") or client.danger),
            header_text=str(values.get("client_header_text") or client.header_text),
            footer_text=str(values.get("client_footer_text") or client.footer_text),
        )
        cards = self.card_metrics(theme_name, columns)
        style, cards = self._apply_composition_layout_runtime(values, style, cards)
        return LayoutContext(
            document_title=document_title,
            section=section,
            settings=values,
            tokens=tokens,
            page=PageMetrics(),
            cards=cards,
            header_footer=self.header_footer_metrics(theme_name),
            visual=PremiumVisualSystem(),
            style=style,
        )


    def _apply_composition_layout_runtime(
        self,
        values: dict,
        style: dict,
        cards: ProductCardMetrics,
    ) -> tuple[dict, ProductCardMetrics]:
        """Apply CompositionProfile layout strategy as concrete render metrics.

        The composer stores declarative strategy names in workspace settings.
        B2 translates those strategies into the same LayoutContext consumed by
        the paginator, preview and PDF renderer. This keeps layout decisions in
        the Layout Engine instead of scattering conditionals across services.
        """
        if not bool(values.get("pdf_composition_runtime_enabled", False)):
            return deepcopy(style), cards

        strategy = str(values.get("pdf_composition_layout_strategy") or "current_behavior")
        runtime_style = deepcopy(style)
        runtime_style["composition_layout_strategy"] = strategy

        vehicle_images = values.get("vehicle_images") or {}
        show_vehicle_heading = bool(values.get("pdf_show_vehicle_on_category", False))
        show_vehicle_media = (
            show_vehicle_heading
            and isinstance(vehicle_images, dict)
            and any(str(path or "").strip() for path in vehicle_images.values())
        )
        show_category_header = any(
            bool(values.get(key, False))
            for key in ("pdf_show_category_banner", "pdf_show_category_description", "pdf_show_category_image")
        )
        section_header_height = 84 if show_category_header else 0
        requested_columns = self._safe_catalog_columns(values.get("preview_columns") or cards.columns or 4)
        density = str(values.get("catalog_card_density") or "comfortable").strip().lower()

        def metrics(
            columns: int,
            card_height: int,
            gap_x: int,
            gap_y: int,
            heading_height: int,
            heading_gap: int,
            block_gap: int,
        ) -> ProductCardMetrics:
            allow_single = columns == 1
            columns = self._safe_catalog_columns(columns, allow_single=allow_single)
            tuned_height = card_height
            tuned_gap_x = gap_x
            tuned_gap_y = gap_y
            tuned_block_gap = block_gap
            if density == "compact":
                tuned_height = max(168, int(card_height * 0.86))
                tuned_gap_x = max(8, int(gap_x * 0.78))
                tuned_gap_y = max(8, int(gap_y * 0.78))
                tuned_block_gap = max(10, int(block_gap * 0.82))
            elif density == "mini":
                tuned_height = max(132, int(card_height * 0.70))
                tuned_gap_x = max(6, int(gap_x * 0.62))
                tuned_gap_y = max(6, int(gap_y * 0.62))
                tuned_block_gap = max(8, int(block_gap * 0.70))
            return ProductCardMetrics(
                columns=columns,
                card_height=tuned_height,
                gap_x=tuned_gap_x,
                gap_y=tuned_gap_y,
                heading_height=heading_height,
                heading_gap=heading_gap,
                block_gap=tuned_block_gap,
                section_header_height=section_header_height,
            )

        if strategy == "product_list":
            runtime_style.update(
                {
                    "card": "runtime_list",
                    "heading": "line",
                    "runtime_density": "list",
                }
            )
            return runtime_style, metrics(
                columns=1,
                card_height=152,
                gap_x=0,
                gap_y=10,
                heading_height=132 if show_vehicle_media else 42,
                heading_gap=10 if show_vehicle_media else 8,
                block_gap=14,
            )

        if strategy == "product_grid":
            runtime_style.update(
                {
                    "card": "runtime_grid",
                    "heading": "line",
                    "runtime_density": "grid",
                }
            )
            gap_x, gap_y, card_height = self._responsive_grid_metrics(requested_columns, 14, 12, 222)
            return runtime_style, metrics(
                columns=requested_columns,
                card_height=card_height,
                gap_x=gap_x,
                gap_y=gap_y,
                heading_height=132 if show_vehicle_media else 42,
                heading_gap=10 if show_vehicle_media else 8,
                block_gap=14,
            )

        if strategy == "cards":
            runtime_style.update(
                {
                    "card": "runtime_showcase",
                    "heading": "split",
                    "runtime_density": "showcase",
                }
            )
            gap_x, gap_y, card_height = self._responsive_grid_metrics(requested_columns, 16, 14, 318)
            return runtime_style, metrics(
                columns=requested_columns,
                card_height=card_height,
                gap_x=gap_x,
                gap_y=gap_y,
                heading_height=142 if show_vehicle_media else 52,
                heading_gap=10,
                block_gap=16,
            )

        if strategy == "category_vehicle_product_grid":
            hero_height = self._responsive_hero_height(
                requested_columns,
                286,
                show_vehicle_media,
            ) if show_vehicle_media else (112 if show_vehicle_heading else 54)
            gap_x, gap_y, card_height = self._responsive_grid_metrics(
                requested_columns,
                18 if show_vehicle_media else 16,
                16 if show_vehicle_media else 14,
                300 if show_vehicle_media else 264,
            )
            column_scale = max(0.78, min(1.08, (3 / requested_columns) ** 0.18))
            runtime_style.update(
                {
                    "card": "runtime_vehicle_grid",
                    "heading": "vehicle_hero",
                    "runtime_density": "vehicle_grid",
                    "vehicle_hero": bool(show_vehicle_heading),
                    "hero_variant": "axion_premium_vehicle" if show_vehicle_media else "compact_vehicle_heading",
                    "hero_height": hero_height,
                    "hero_logo_size": int(round(104 * column_scale)),
                    "hero_image_ratio": 0.52,
                    "hero_bar_height": 6,
                    "card_image_ratio": 0.63,
                    "column_scale": column_scale,
                }
            )
            return runtime_style, metrics(
                columns=requested_columns,
                card_height=card_height,
                gap_x=gap_x,
                gap_y=gap_y,
                heading_height=hero_height,
                heading_gap=14 if show_vehicle_media else (10 if show_vehicle_heading else 10),
                block_gap=16,
            )

        if section_header_height or show_vehicle_media:
            runtime_style["vehicle_hero"] = bool(show_vehicle_media)
            if show_vehicle_media:
                runtime_style["card"] = "runtime_vehicle_grid"
                runtime_style["heading"] = "vehicle_hero"
                runtime_style["runtime_density"] = "vehicle_grid"
                runtime_style["hero_variant"] = "axion_premium_vehicle"
                runtime_style["hero_height"] = self._responsive_hero_height(requested_columns, 286, True)
                runtime_style["hero_logo_size"] = int(round(104 * max(0.78, min(1.08, (3 / requested_columns) ** 0.18))))
                runtime_style["hero_image_ratio"] = 0.52
                runtime_style["hero_bar_height"] = 6
                runtime_style["card_image_ratio"] = 0.63
                runtime_style["column_scale"] = max(0.78, min(1.08, (3 / requested_columns) ** 0.18))
            gap_x, gap_y, card_height = self._responsive_grid_metrics(
                requested_columns,
                18 if show_vehicle_media else cards.gap_x,
                16 if show_vehicle_media else cards.gap_y,
                300 if show_vehicle_media else cards.card_height,
            )
            return runtime_style, metrics(
                columns=requested_columns if show_vehicle_media else cards.columns,
                card_height=card_height if show_vehicle_media else cards.card_height,
                gap_x=gap_x if show_vehicle_media else cards.gap_x,
                gap_y=gap_y if show_vehicle_media else cards.gap_y,
                heading_height=runtime_style.get("hero_height", cards.heading_height) if show_vehicle_media else cards.heading_height,
                heading_gap=14 if show_vehicle_media else cards.heading_gap,
                block_gap=16 if show_vehicle_media else cards.block_gap,
            )
        return runtime_style, cards

    def automaker_color(
        self,
        section: str,
        fallback: str = "#0A84FF",
        index: int | None = None,
    ) -> str:
        key = str(section or "").upper().replace("/", " / ").strip()
        if key in self._AUTOMAKER_COLORS:
            return self._AUTOMAKER_COLORS[key]
        if index is not None:
            return self._FALLBACK_COLORS[index % len(self._FALLBACK_COLORS)]
        return fallback


DESIGN_REGISTRY = DesignRegistry()
