from __future__ import annotations

from datetime import date
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw

from axion.engines.theme_engine.design.models import LayoutContext
from axion.engines.theme_engine.design.registry import DESIGN_REGISTRY, DesignRegistry


class CatalogPageLayout:
    def __init__(self, engine, registry: DesignRegistry | None = None) -> None:
        self.engine = engine
        self.registry = registry or DESIGN_REGISTRY

    def _is_dark_theme(self, context: LayoutContext) -> bool:
        paper = str(context.tokens.paper or "").lstrip("#")
        try:
            red, green, blue = int(paper[0:2], 16), int(paper[2:4], 16), int(paper[4:6], 16)
        except (ValueError, IndexError):
            return False
        return (red + green + blue) < 180

    def _surface_fill(self, context: LayoutContext) -> str:
        return "#111827" if self._is_dark_theme(context) else context.visual.surface.surface

    def _surface_alt(self, context: LayoutContext) -> str:
        return "#1E293B" if self._is_dark_theme(context) else context.visual.surface.surface_alt

    def _border_color(self, context: LayoutContext) -> str:
        return "#334155" if self._is_dark_theme(context) else context.visual.surface.border

    def _shadow_color(self, context: LayoutContext) -> str:
        return "#020617" if self._is_dark_theme(context) else "#CBD6E4"

    @staticmethod
    def _mix_color(color_a: str, color_b: str, ratio: float) -> str:
        ratio = max(0.0, min(1.0, float(ratio)))
        a = ImageColor.getrgb(color_a)
        b = ImageColor.getrgb(color_b)
        mixed = tuple(int(round(a[index] + (b[index] - a[index]) * ratio)) for index in range(3))
        return "#{:02X}{:02X}{:02X}".format(*mixed)

    def _draw_vertical_gradient(
        self,
        draw: ImageDraw.ImageDraw,
        box: tuple[int, int, int, int],
        top: str,
        bottom: str,
    ) -> None:
        x1, y1, x2, y2 = [int(value) for value in box]
        height = max(1, y2 - y1)
        for offset in range(height):
            ratio = offset / max(1, height - 1)
            draw.line((x1, y1 + offset, x2, y1 + offset), fill=self._mix_color(top, bottom, ratio))

    def render_catalog(
        self,
        document_title: str,
        section: str,
        blocks: list[dict],
        page_index: int,
        total_pages: int,
        columns: int,
        settings: dict,
    ) -> Image.Image:
        context = self.registry.layout_context(document_title, section, settings, columns)
        image = Image.new("RGB", context.page.size, context.tokens.background)
        draw = ImageDraw.Draw(image)
        accent = self.registry.automaker_color(section, context.tokens.primary)
        self.draw_page_background(draw, context)
        self.draw_header(image, draw, context, accent, page_index=page_index, total_pages=total_pages)
        self.draw_side_label(image, context, accent)
        self.draw_cards(image, draw, blocks, context, accent)
        self.draw_footer(draw, page_index, total_pages, context, accent, section)
        return image

    def render_index(
        self,
        document_title: str,
        entries: list,
        page_index: int,
        total_pages: int,
        columns: int,
        settings: dict,
    ) -> Image.Image:
        context = self.registry.layout_context(document_title, "INDICE GERAL", settings, columns)
        image = Image.new("RGB", context.page.size, context.tokens.background)
        draw = ImageDraw.Draw(image)
        accent = context.tokens.primary
        self.draw_page_background(draw, context)
        self.draw_header(image, draw, context, accent, is_index=True, page_index=page_index, total_pages=total_pages)
        self.draw_index(draw, entries, context)
        self.draw_footer(draw, page_index, total_pages, context, accent, "INDICE GERAL")
        return image

    def render_empty(self, title: str) -> Image.Image:
        context = self.registry.layout_context(title, "CATALOGO", {}, 4)
        image = Image.new("RGB", context.page.size, context.tokens.background)
        draw = ImageDraw.Draw(image)
        self.draw_page_background(draw, context)
        self.draw_header(image, draw, context, context.tokens.primary, page_index=1, total_pages=1)
        draw.text(
            (context.page.content_left, 310),
            "Nenhum produto encontrado para gerar o catalogo.",
            fill=context.tokens.muted,
            font=self.engine.font_body,
        )
        self.draw_footer(draw, 1, 1, context, context.tokens.primary, "CATALOGO")
        return image

    def content_bounds(self, context: LayoutContext, include_sidebar: bool = True) -> tuple[int, int]:
        left = context.page.content_left
        right = context.page.content_right - context.visual.layout.grid_width_trim
        sidebar_width = context.header_footer.sidebar_width if include_sidebar else 0
        if sidebar_width:
            if context.header_footer.sidebar_position == "left":
                left += sidebar_width + 24
            else:
                right -= sidebar_width + 10
        return left, right

    def draw_page_background(self, draw: ImageDraw.ImageDraw, context: LayoutContext) -> None:
        """AXION Premium page background.

        Keep the page clean and stable while the single official theme is being
        polished. This avoids the old multi-theme side bars leaking into the
        catalogue while we are still defining the final visual language.
        """
        surface = context.visual.surface
        draw.rectangle((0, 0, context.page.width, context.page.height), fill=surface.page_background)
        sheet_x1, sheet_y1, sheet_x2, sheet_y2 = context.page.sheet_box
        shadow_dx = context.page.sheet_shadow_dx
        shadow_dy = context.page.sheet_shadow_dy
        draw.rounded_rectangle(
            (
                sheet_x1 + shadow_dx,
                sheet_y1 + shadow_dy,
                sheet_x2 + shadow_dx,
                sheet_y2 + shadow_dy,
            ),
            radius=context.page.sheet_radius,
            fill=surface.sheet_shadow,
        )
        draw.rounded_rectangle(
            (
                sheet_x1 + shadow_dx // 2,
                sheet_y1 + shadow_dy // 2,
                sheet_x2 + shadow_dx // 2,
                sheet_y2 + shadow_dy // 2,
            ),
            radius=context.page.sheet_radius,
            fill="#DCE4EF",
        )
        draw.rounded_rectangle(
            context.page.sheet_box,
            radius=context.page.sheet_radius,
            fill=surface.sheet,
            outline=surface.sheet_border,
            width=1,
        )
        draw.rounded_rectangle(
            (sheet_x1 + 12, sheet_y1 + 12, sheet_x2 - 12, sheet_y2 - 12),
            radius=max(8, context.page.sheet_radius - 4),
            outline="#F7FAFD",
            width=1,
        )

    def draw_header(
        self,
        image: Image.Image,
        draw: ImageDraw.ImageDraw,
        context: LayoutContext,
        accent: str,
        is_index: bool = False,
        page_index: int = 1,
        total_pages: int = 1,
    ) -> None:
        style = context.style
        x, right = self.content_bounds(context, include_sidebar=not is_index)
        y = context.visual.layout.header_y
        header_style = style.get("header")
        if style.get("header_bar"):
            band_h = 96 if header_style == "industrial" else 82
            draw.rounded_rectangle(
                (x, 46, right, 46 + band_h),
                radius=10 if header_style != "industrial" else 2,
                fill=accent,
            )
            draw.rectangle((x, 46 + band_h, right, 46 + band_h + 8), fill=context.tokens.secondary)
            title_color = "#FFFFFF"
            muted_color = "#E2E8F0"
            title_y = 64
        else:
            title_color = context.tokens.text
            muted_color = context.tokens.muted
            title_y = y
            if header_style == "automotive":
                draw.polygon(
                    [(right - 250, 32), (right, 32), (right - 95, 132), (right - 345, 132)],
                    fill=self.engine._lighten(accent, 0.72),
                )
                draw.line((right - 330, 38, right - 445, 132), fill=accent, width=8)
            elif header_style == "editorial":
                draw.rectangle((x, 38, x + 8, 126), fill=accent)
                draw.rectangle((x + 18, 38, x + 64, 44), fill=accent)

        show_client_logo = bool(context.settings.get("pdf_show_client_logo", True))
        logo_path = Path(str(context.settings.get("client_logo_path") or "")) if show_client_logo else Path("")
        brand_box_w = context.header_footer.logo_width + 20
        if logo_path.is_file():
            logo_box = (x, y - 34, x + context.header_footer.logo_width, y + 100)
            if style.get("header_bar"):
                draw.rounded_rectangle(logo_box, radius=12, fill="#FFFFFF")
            self.engine._paste_logo_centered(image, logo_path, logo_box, padding=4)
        else:
            brand = str(
                context.settings.get("pdf_header_left")
                or context.settings.get("pdf_header_brand")
                or context.settings.get("client_name")
                or context.document_title
            ).upper()
            brand_font = self.engine._fit_font(
                draw,
                brand,
                brand_box_w,
                context.visual.typography.brand_max,
                context.visual.typography.brand_min,
                bold=True,
            )
            brand_x = x + (22 if header_style == "editorial" and not style.get("header_bar") else 0)
            self.engine._draw_text_fit(
                draw,
                brand,
                brand_x,
                y - 2,
                brand_box_w,
                brand_font,
                title_color if style.get("header_bar") else context.tokens.text,
            )

        title = "INDICE GERAL" if is_index else str(context.section or "CATALOGO").upper()
        title_max_w = max(360, right - (x + brand_box_w + 40))
        title_font = self.engine._fit_font(
            draw,
            title,
            title_max_w,
            int(style.get("title_size", context.visual.typography.title_max)),
            context.visual.typography.title_min,
            bold=True,
        )
        title_w = draw.textbbox((0, 0), title, font=title_font)[2]
        title_x = max(x + brand_box_w + 38, right - title_w)
        draw.text((title_x, title_y - 2), title, fill=title_color, font=title_font)

        subtitle = str(context.settings.get("pdf_header_center") or "").strip() or (
            "Localize rapidamente a montadora desejada."
            if is_index
            else str(context.document_title or "Catalogo comercial")
        )
        subtitle = self._format_template(subtitle, page_index, total_pages, context)
        subtitle = self.engine._ellipsize(
            draw,
            subtitle,
            max(260, right - title_x),
            self.engine.font_small,
        )
        subtitle_box = draw.textbbox((0, 0), subtitle, font=self.engine.font_small)
        draw.text(
            (right - (subtitle_box[2] - subtitle_box[0]), title_y + 52),
            subtitle,
            fill=muted_color,
            font=self.engine.font_small,
        )
        header_right = self._format_template(
            str(context.settings.get("pdf_header_right") or ""),
            page_index,
            total_pages,
            context,
        ).upper()
        if header_right:
            right_font = self.engine._fit_font(draw, header_right, 260, 13, 9, bold=True)
            right_box = draw.textbbox((0, 0), header_right, font=right_font)
            draw.text(
                (right - (right_box[2] - right_box[0]), 28),
                header_right,
                fill=muted_color,
                font=right_font,
            )

        if not style.get("header_bar"):
            line_y = context.page.header_height - 26
            rule_h = context.visual.layout.header_rule_height
            draw.rounded_rectangle((x, line_y, right, line_y + rule_h), radius=3, fill=context.visual.surface.rule)
            fill_w = 460 if header_style in {"editorial", "automotive"} else 330
            draw.rounded_rectangle(
                (x, line_y, min(right, x + fill_w), line_y + rule_h),
                radius=3,
                fill=accent,
            )

    def draw_side_label(self, image: Image.Image, context: LayoutContext, accent: str) -> None:
        if context.style.get("sidebar") == "none":
            return
        width = context.header_footer.sidebar_width
        draw = ImageDraw.Draw(image)
        if context.header_footer.sidebar_position == "left":
            bar_x1, bar_x2 = 0, width
            draw.rectangle((bar_x1, 0, bar_x2, context.page.height), fill=accent)
            draw.rectangle((bar_x2, 0, bar_x2 + 8, context.page.height), fill=context.tokens.secondary)
            paste_x = max(0, bar_x1 + (width - 52) // 2)
            rotation = 270
        else:
            bar_x1, bar_x2 = context.page.width - width, context.page.width
            draw.rectangle((bar_x1, 0, bar_x2, context.page.height), fill=accent)
            draw.rectangle((bar_x1 - 8, 0, bar_x1, context.page.height), fill=context.tokens.soft)
            paste_x = bar_x1 + max(0, (width - 52) // 2)
            rotation = 90
        if width <= 40:
            return
        label = str(context.section or "CATALOGO").upper()
        label_font = self.engine._fit_font(draw, label, 620, 18, 11, bold=True)
        label = self.engine._ellipsize(draw, label, 620, label_font)
        label_image = Image.new("RGBA", (680, 52), (0, 0, 0, 0))
        label_draw = ImageDraw.Draw(label_image)
        label_box = label_draw.textbbox((0, 0), label, font=label_font)
        label_draw.text(
            ((680 - (label_box[2] - label_box[0])) // 2, 13),
            label,
            fill="#FFFFFF",
            font=label_font,
        )
        rotated = label_image.rotate(rotation, expand=True)
        image.paste(
            rotated.convert("RGB"),
            (paste_x, (context.page.height - rotated.height) // 2),
            rotated.split()[-1],
        )

    def draw_index(self, draw: ImageDraw.ImageDraw, entries: list, context: LayoutContext) -> None:
        x = context.page.content_left
        y = context.page.header_height + 138
        draw.text((x, y - 78), "INDICE", fill=context.tokens.text, font=self.engine.font_title)
        column_gap = 70
        column_width = (context.page.content_right - context.page.content_left - column_gap) // 2
        row_height = 64
        for index, entry in enumerate(entries):
            automaker = str(entry[0]).upper()
            page_no = entry[3] if len(entry) > 3 else "-"
            column = index % 2
            row = index // 2
            text_x = x + column * (column_width + column_gap)
            text_y = y + row * row_height
            color = self.registry.automaker_color(
                automaker,
                context.tokens.primary,
                index=index,
            )
            draw.rounded_rectangle((text_x, text_y + 11, text_x + 18, text_y + 29), radius=4, fill=color)
            draw.text((text_x + 36, text_y), automaker[:26], fill=context.tokens.text, font=self.engine.font_vehicle)
            page_text = f"{int(page_no):03d}" if str(page_no).isdigit() else str(page_no)
            page_box = draw.textbbox((0, 0), page_text, font=self.engine.font_vehicle)
            draw.text(
                (text_x + column_width - (page_box[2] - page_box[0]), text_y),
                page_text,
                fill=context.tokens.text,
                font=self.engine.font_vehicle,
            )
            dot_start = text_x + 340
            dot_end = text_x + column_width - 70
            for dot_x in range(dot_start, dot_end, 16):
                draw.ellipse((dot_x, text_y + 28, dot_x + 3, text_y + 31), fill="#CBD5E1")

    def _composition_enabled(self, context: LayoutContext) -> bool:
        return bool(context.settings.get("pdf_composition_runtime_enabled", False))

    def _composition_flag(self, context: LayoutContext, key: str, default: bool) -> bool:
        if not self._composition_enabled(context):
            return default
        return bool(context.settings.get(key, default))

    def _composition_strategy(self, context: LayoutContext, key: str, default: str = "current_behavior") -> str:
        if not self._composition_enabled(context):
            return default
        return str(context.settings.get(key) or default)


    @staticmethod
    def _asset_key(*parts: str) -> str:
        return "||".join(str(part or "").strip().upper() for part in parts)

    def _vehicle_image_path(self, context: LayoutContext, automaker: str, vehicle: str) -> str:
        images = context.settings.get("vehicle_images") or {}
        if not isinstance(images, dict):
            return ""
        raw_vehicle = self._raw_vehicle_asset_name(vehicle)
        candidates = [
            self._asset_key(automaker, vehicle),
            self._asset_key(automaker, raw_vehicle),
            self._asset_key("", vehicle),
            self._asset_key("", raw_vehicle),
            str(vehicle or "").strip().upper(),
            raw_vehicle.strip().upper(),
        ]
        for key in candidates:
            path = str(images.get(key) or "").strip()
            if path and Path(path).is_file():
                return path
        return ""

    @staticmethod
    def _raw_vehicle_asset_name(vehicle: str) -> str:
        text = str(vehicle or "").strip()
        for separator in (" • ", " - ", " – ", " — "):
            if separator in text:
                return text.split(separator, 1)[0].strip()
        return text

    def _brand_logo_path(self, context: LayoutContext, automaker: str) -> str:
        logos = context.settings.get("brand_logos") or {}
        if not isinstance(logos, dict):
            return ""
        key = str(automaker or "").strip().upper()
        path = str(logos.get(key) or "").strip()
        if path and Path(path).is_file():
            return path
        return ""

    def _draw_generated_brand_mark(
        self,
        draw: ImageDraw.ImageDraw,
        box: tuple[int, int, int, int],
        brand: str,
        accent: str,
        context: LayoutContext,
    ) -> None:
        x1, y1, x2, y2 = box
        draw.rounded_rectangle((x1, y1, x2, y2), radius=8, fill="#FFFFFF", outline=self.engine._lighten(accent, 0.58), width=1)
        initials = "".join(part[:1] for part in str(brand or "AXION").replace("/", " ").split()[:3]).upper() or "A"
        font = self.engine._fit_font(draw, initials, max(20, x2 - x1 - 12), 18, 10, bold=True)
        bbox = draw.textbbox((0, 0), initials, font=font)
        draw.text(
            (x1 + ((x2 - x1) - (bbox[2] - bbox[0])) // 2, y1 + ((y2 - y1) - (bbox[3] - bbox[1])) // 2 - 2),
            initials,
            fill=accent,
            font=font,
        )


    def _first_existing_image_path(self, cards: list[dict]) -> str:
        for card in cards:
            image_path = str(card.get("image_path") or "").strip()
            if image_path and Path(image_path).is_file():
                return image_path
        return ""

    def _category_description(self, cards: list[dict]) -> str:
        brands = sorted({str(card.get("brand") or "").strip().upper() for card in cards if str(card.get("brand") or "").strip()})
        count = len(cards)
        if brands:
            brand_text = ", ".join(brands[:4])
            suffix = "..." if len(brands) > 4 else ""
            return f"{count} itens nesta seção. Marcas: {brand_text}{suffix}"
        return f"{count} itens nesta seção."

    def draw_category_composition_header(
        self,
        image: Image.Image,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        end_x: int,
        section: str,
        cards: list[dict],
        context: LayoutContext,
        accent: str,
    ) -> int:
        show_banner = self._composition_flag(context, "pdf_show_category_banner", False)
        show_description = self._composition_flag(context, "pdf_show_category_description", False)
        show_image = self._composition_flag(context, "pdf_show_category_image", False)
        image_strategy = self._composition_strategy(context, "pdf_composition_category_image_strategy")

        if not (show_banner or show_description or show_image):
            return y

        header_h = 68 if show_image else 52
        if show_banner:
            header_h = 74
        draw.rounded_rectangle(
            (x, y, end_x, y + header_h),
            radius=9,
            fill="#F8FAFC",
            outline=context.visual.surface.border_soft,
            width=1,
        )
        draw.rounded_rectangle((x + 18, y + header_h - 12, x + 106, y + header_h - 8), radius=2, fill=accent)
        draw.line((x + 118, y + header_h - 10, end_x - 24, y + header_h - 10), fill=context.visual.surface.rule, width=1)
        if show_banner:
            draw.rectangle((x, y, x + 8, y + header_h), fill=accent)
            draw.rectangle((end_x - 92, y, end_x, y + header_h), fill=self.engine._lighten(accent, 0.90))

        text_x = x + 24
        image_path = self._brand_logo_path(context, section)
        if show_image and image_strategy != "none":
            box = (x + 20, y + 10, x + 70, y + header_h - 14)
            if image_path:
                self.draw_product_image(image, draw, box, image_path)
            else:
                self._draw_generated_brand_mark(draw, box, section, accent, context)
            text_x = x + 86

        title = str(section or "CATÁLOGO").upper()
        title_width = max(180, end_x - text_x - 190)
        title_font = self.engine._fit_font(draw, title, title_width, 17, 12, bold=True)
        self.engine._draw_text_fit(
            draw,
            title,
            text_x,
            y + 14,
            title_width,
            title_font,
            context.tokens.text,
        )
        count_text = f"{len(cards)} PRODUTOS"
        count_font = self.engine._fit_font(draw, count_text, 150, 13, 9, bold=True)
        count_box = (end_x - 168, y + 13, end_x - 24, y + 39)
        draw.rounded_rectangle(count_box, radius=13, fill="#FFFFFF", outline=context.visual.surface.border_soft, width=1)
        draw.rounded_rectangle((count_box[0] + 10, count_box[1] + 8, count_box[0] + 18, count_box[1] + 16), radius=3, fill=accent)
        self.engine._draw_text_fit(draw, count_text, count_box[0] + 26, count_box[1] + 6, count_box[2] - count_box[0] - 34, count_font, context.visual.surface.ink)
        if show_description:
            description = self._category_description(cards)
            self.engine._draw_wrapped_limited(
                draw,
                description,
                text_x,
                y + 36,
                title_width,
                1,
                self.engine.font_small,
                context.tokens.muted,
                line_h=14,
            )
        return y + header_h + 16

    def draw_cards(
        self,
        image: Image.Image,
        draw: ImageDraw.ImageDraw,
        blocks: list[dict],
        context: LayoutContext,
        accent: str,
    ) -> None:
        start_x, end_x = self.content_bounds(context, include_sidebar=True)
        y = context.page.content_top
        card_width = int(
            (
                end_x
                - start_x
                - context.cards.gap_x * (context.cards.columns - 1)
            )
            / context.cards.columns
        )
        all_cards = [card for block in blocks for card in list(block.get("cards", []))]
        y = self.draw_category_composition_header(
            image,
            draw,
            start_x,
            y,
            end_x,
            section=context.section,
            cards=all_cards,
            context=context,
            accent=accent,
        )
        show_vehicle_heading = self._composition_flag(context, "pdf_show_vehicle_on_category", True)
        for block in blocks:
            vehicle = str(block.get("vehicle") or "Sem veiculo").upper()
            cards = list(block.get("cards", []))
            if not cards:
                continue
            required = context.cards.block_height(len(cards))
            if not show_vehicle_heading:
                required -= context.cards.heading_height + context.cards.heading_gap
            if y + required > context.page.content_bottom:
                available = max(0, context.page.content_bottom - y)
                fixed = context.cards.block_gap
                if show_vehicle_heading:
                    fixed += context.cards.heading_height + context.cards.heading_gap
                remaining = available - fixed
                if remaining < context.cards.card_height:
                    break
                row_step = context.cards.card_height + context.cards.gap_y
                rows = 1 + max(0, (remaining - context.cards.card_height) // row_step)
                safe_count = max(0, int(rows) * context.cards.columns)
                cards = cards[:safe_count]
                if not cards:
                    break
                required = context.cards.block_height(len(cards))
                if not show_vehicle_heading:
                    required -= context.cards.heading_height + context.cards.heading_gap
            if show_vehicle_heading:
                self.draw_vehicle_heading(image, draw, start_x, y, end_x, vehicle, cards, accent, context)
                cards_y = y + context.cards.heading_height + context.cards.heading_gap
            else:
                cards_y = y
            for index, item in enumerate(cards):
                column = index % context.cards.columns
                row = index // context.cards.columns
                card_x = start_x + column * (card_width + context.cards.gap_x)
                card_y = cards_y + row * (context.cards.card_height + context.cards.gap_y)
                self.draw_card(
                    image,
                    draw,
                    card_x,
                    card_y,
                    item,
                    card_width,
                    context.cards.card_height,
                    accent,
                    context,
                )
            y += required

    def draw_vehicle_heading(
        self,
        image: Image.Image,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        end_x: int,
        vehicle: str,
        cards: list[dict],
        accent: str,
        context: LayoutContext,
    ) -> None:
        """Draw the vehicle hero used by preview and PDF.

        STAGE B3.2.6: the vehicle header becomes a premium hero section.
        It is intentionally rendered here, in the shared layout runtime, so
        Preview and exported PDF keep the same visual result.
        """
        vehicle_image_path = self._vehicle_image_path(context, context.section, vehicle)
        has_vehicle_media = (
            bool(vehicle_image_path)
            and self._composition_flag(context, "pdf_show_vehicle_on_category", True)
            and context.cards.heading_height >= 240
        )
        logo_path = self._brand_logo_path(context, context.section)
        heading_h = context.cards.heading_height

        if has_vehicle_media:
            header_box = (x, y, end_x, y + heading_h)
            hero_radius = context.visual.layout.hero_radius
            bar_h = int(context.style.get("hero_bar_height", 8) or 8)
            width = end_x - x
            bottom_band_h = min(52, max(44, heading_h // 6))
            band_top = y + heading_h - bottom_band_h

            draw.rounded_rectangle(
                (
                    x + context.visual.layout.hero_shadow_dx,
                    y + context.visual.layout.hero_shadow_dy,
                    end_x + context.visual.layout.hero_shadow_dx,
                    y + heading_h + context.visual.layout.hero_shadow_dy,
                ),
                radius=hero_radius,
                fill=context.visual.surface.shadow_strong,
            )
            draw.rounded_rectangle(
                header_box,
                radius=hero_radius,
                fill=context.visual.surface.surface,
            )
            self._draw_vertical_gradient(
                draw,
                (x + 2, y + 2, end_x - 2, y + heading_h - 2),
                "#FFFFFF",
                "#F4F8FD",
            )
            draw.rounded_rectangle(header_box, radius=hero_radius, outline="#C9D5E4", width=1)
            draw.rounded_rectangle(
                (x + 2, y + 2, end_x - 2, y + heading_h - 2),
                radius=max(4, hero_radius - 2),
                outline="#FFFFFF",
                width=1,
            )

            top_glow = self.engine._lighten(accent, 0.94)
            draw.rectangle((x + 1, y + 1, end_x - 1, y + 14), fill="#FFFFFF")
            sweep_left = x + int(width * 0.44)
            draw.polygon(
                [
                    (sweep_left, y + 14),
                    (end_x - 22, y + 14),
                    (end_x - 88, band_top - 8),
                    (x + int(width * 0.39), band_top - 8),
                ],
                fill="#EEF4FA",
            )
            draw.line((sweep_left + 20, y + 30, end_x - 90, band_top - 18), fill="#DDE7F2", width=2)
            draw.line((sweep_left + 82, y + 30, end_x - 28, band_top - 20), fill="#FFFFFF", width=2)
            draw.rectangle((x + 1, band_top - bar_h, end_x - 1, band_top), fill=accent)
            draw.rectangle((x + int(width * 0.68), band_top - bar_h, end_x - 1, band_top), fill=context.tokens.secondary)
            draw.rectangle((x + 1, band_top, end_x - 1, y + heading_h - 1), fill=context.visual.surface.surface_alt)
            draw.line((x + 1, band_top, end_x - 1, band_top), fill="#CBD5E1", width=1)
            draw.rectangle((x + 32, band_top + 18, x + 122, band_top + 22), fill=accent)
            draw.rectangle((x + 136, band_top + 19, end_x - 260, band_top + 21), fill=context.visual.surface.rule)

            logo_size = min(int(context.style.get("hero_logo_size", 104) or 104), max(78, heading_h - bottom_band_h - 54))
            logo_box = (x + 34, y + 30, x + 34 + logo_size, y + 30 + logo_size)
            draw.rounded_rectangle((logo_box[0] + 3, logo_box[1] + 4, logo_box[2] + 3, logo_box[3] + 4), radius=14, fill=context.visual.surface.shadow)
            draw.rounded_rectangle(logo_box, radius=14, fill="#FFFFFF", outline=context.visual.surface.border, width=1)
            if logo_path:
                self.draw_product_image(image, draw, (logo_box[0] + 10, logo_box[1] + 10, logo_box[2] - 10, logo_box[3] - 10), logo_path)
            else:
                self._draw_generated_brand_mark(draw, logo_box, context.section, accent, context)

            car_box = (
                max(x + 500, x + int(width * 0.47)),
                y + 12,
                end_x - 24,
                band_top - 2,
            )
            text_x = logo_box[2] + 28
            text_right = max(text_x + 250, car_box[0] - 26)

            brand = str(context.section or "MARCA").strip().upper()
            model = str(vehicle or "VEÍCULO").strip().upper()
            period = self._vehicle_period(cards) or str(context.settings.get("vehicle_period") or "").strip()
            if not period:
                period = str(context.settings.get(f"vehicle_period_{self._asset_key(context.section, vehicle)}") or "").strip()

            label_font = self.engine._fit_font(draw, brand, max(160, text_right - text_x), 12, 8, bold=True)
            self.engine._draw_text_fit(draw, brand, text_x, y + 34, max(160, text_right - text_x), label_font, context.visual.surface.ink_muted)

            brand_font = self.engine._fit_font(draw, brand, max(190, text_right - text_x), 34, 22, bold=True)
            self.engine._draw_text_fit(draw, brand, text_x, y + 52, max(190, text_right - text_x), brand_font, context.visual.surface.ink)

            model_font = self.engine._fit_font(draw, model, max(230, text_right - text_x), 22, 15, bold=True)
            self.engine._draw_text_fit(draw, model, text_x, y + 94, max(230, text_right - text_x), model_font, context.visual.surface.ink)

            if period:
                period_font = self.engine._fit_font(draw, period, 210, 18, 12, bold=False)
                draw.text((text_x, y + 122), period, fill=context.tokens.text, font=period_font)

            subtitle = str(context.settings.get("vehicle_hero_subtitle") or "Catalogo tecnico de pecas e aplicacoes").upper()
            subtitle = self.engine._ellipsize(draw, subtitle, max(260, text_right - text_x), self.engine.font_tiny)
            draw.text((text_x, band_top + 17), subtitle, fill=context.visual.surface.ink_muted, font=self.engine.font_tiny)

            count_text = f"{len(cards)} PRODUTOS"
            count_font = self.engine._fit_font(draw, count_text, 160, 16, 10, bold=True)
            count_box = (end_x - 210, band_top + 13, end_x - 34, band_top + 43)
            draw.rounded_rectangle(count_box, radius=15, fill="#EEF4FF", outline=context.visual.surface.border, width=1)
            draw.rounded_rectangle((count_box[0] + 12, count_box[1] + 8, count_box[0] + 24, count_box[1] + 20), radius=3, fill=accent)
            self.engine._draw_text_fit(draw, count_text, count_box[0] + 34, count_box[1] + 7, count_box[2] - count_box[0] - 46, count_font, context.visual.surface.ink)

            draw.ellipse((car_box[0] + 44, car_box[3] - 24, car_box[2] - 24, car_box[3] + 10), fill="#D7E0EA")
            draw.rectangle((car_box[0] + 14, car_box[3] - 8, car_box[2] - 8, car_box[3] - 5), fill=top_glow)
            self.draw_product_image(image, draw, car_box, vehicle_image_path, framed=False)
            return

        heading = context.style.get("heading")
        if heading == "vehicle_hero" and heading_h >= 100:
            header_box = (x, y, end_x, y + heading_h)
            draw.rounded_rectangle(
                header_box,
                radius=context.visual.layout.hero_radius,
                fill=context.visual.surface.surface,
            )
            self._draw_vertical_gradient(draw, (x + 2, y + 2, end_x - 2, y + heading_h - 2), "#FFFFFF", "#F5F8FC")
            draw.rounded_rectangle(header_box, radius=context.visual.layout.hero_radius, outline="#C9D5E4", width=1)
            draw.rectangle((x, y, x + 12, y + heading_h), fill=accent)
            draw.rectangle((x + 12, y, end_x, y + 6), fill=context.tokens.secondary)

            logo_box = (x + 26, y + 22, x + 96, y + 86)
            if logo_path:
                draw.rounded_rectangle(logo_box, radius=12, fill=context.visual.surface.surface, outline=context.visual.surface.rule, width=1)
                self.draw_product_image(
                    image,
                    draw,
                    (logo_box[0] + 8, logo_box[1] + 8, logo_box[2] - 8, logo_box[3] - 8),
                    logo_path,
                )
            else:
                self._draw_generated_brand_mark(draw, logo_box, context.section, accent, context)

            brand = str(context.section or "MARCA").strip().upper()
            model = str(vehicle or "VEÍCULO").strip().upper()
            period = self._vehicle_period(cards) or str(context.settings.get("vehicle_period") or "").strip()
            if not period:
                period = str(context.settings.get(f"vehicle_period_{self._asset_key(context.section, vehicle)}") or "").strip()

            text_x = x + 116
            text_right = max(text_x + 220, end_x - 170)
            draw.text((text_x, y + 22), brand, fill=context.visual.surface.ink_muted, font=self.engine.font_tiny)
            model_font = self.engine._fit_font(draw, model, max(220, text_right - text_x), context.visual.typography.hero_title_max, 22, bold=True)
            self.engine._draw_text_fit(draw, model, text_x, y + 42, max(220, text_right - text_x), model_font, context.tokens.text)

            chip_y = min(y + heading_h - 42, y + 88)
            if period:
                period_w = min(210, max(116, text_right - text_x))
                period_box = (text_x, chip_y, text_x + period_w, chip_y + 30)
                draw.rounded_rectangle(period_box, radius=15, fill=accent)
                period_font = self.engine._fit_font(draw, period, period_w - 24, 16, 10, bold=True)
                draw.text((period_box[0] + 12, period_box[1] + 7), period, fill="#FFFFFF", font=period_font)

            count_text = f"{len(cards)} PRODUTOS"
            count_font = self.engine._fit_font(draw, count_text, 130, 16, 10, bold=True)
            count_box = (end_x - 146, chip_y, end_x - 24, chip_y + 30)
            draw.rounded_rectangle(count_box, radius=15, fill=context.visual.surface.surface_alt, outline=context.visual.surface.rule, width=1)
            self.engine._draw_text_fit(draw, count_text, count_box[0] + 12, count_box[1] + 7, count_box[2] - count_box[0] - 24, count_font, context.visual.surface.ink)
            draw.rectangle((x + 28, y + heading_h - 10, min(end_x, x + 260), y + heading_h - 6), fill=accent)
            draw.rectangle((min(end_x, x + 270), y + heading_h - 9, end_x - 24, y + heading_h - 7), fill=context.visual.surface.rule)
            return

        max_width = max(180, end_x - x - 42)
        if heading == "industrial" or context.style.get("header") == "industrial":
            draw.rectangle((x, y, end_x, y + heading_h), fill=accent)
            font = self.engine._fit_font(draw, vehicle, max_width, 24, 15, bold=True)
            self.engine._draw_text_fit(draw, vehicle, x + 20, y + 9, max_width, font, "#FFFFFF")
        elif heading == "stripe":
            draw.rounded_rectangle(
                (x, y, end_x, y + heading_h),
                radius=8,
                fill=self.engine._lighten(accent, 0.86),
            )
            draw.rectangle((x, y, x + 10, y + heading_h), fill=accent)
            font = self.engine._fit_font(draw, vehicle, max_width, 24, 15, bold=True)
            self.engine._draw_text_fit(draw, vehicle, x + 24, y + 9, max_width, font, context.tokens.text)
        elif heading == "split":
            draw.text(
                (x, y),
                self.engine._ellipsize(draw, vehicle, max_width, self.engine.font_vehicle),
                fill=context.tokens.text,
                font=self.engine.font_vehicle,
            )
            draw.rectangle((x, y + heading_h - 14, min(end_x, x + 160), y + heading_h - 10), fill=accent)
            draw.rectangle((x + 170, y + heading_h - 12, end_x, y + heading_h - 10), fill=context.visual.surface.rule)
        else:
            font = self.engine._fit_font(draw, vehicle, max_width, 24, 15, bold=True)
            self.engine._draw_text_fit(draw, vehicle, x, y, max_width, font, context.tokens.text)
            draw.rectangle((x, y + heading_h - 14, end_x, y + heading_h - 11), fill=context.visual.surface.rule)
            draw.rectangle((x, y + heading_h - 14, min(end_x, x + 270), y + heading_h - 11), fill=accent)

    def _vehicle_period(self, cards: list[dict]) -> str:
        years: list[int] = []
        for card in cards:
            for key in ("year", "ano", "start_year", "end_year", "application", "description"):
                value = str(card.get(key) or "")
                for match in __import__("re").findall(r"(?:19|20)\d{2}", value):
                    try:
                        years.append(int(match))
                    except ValueError:
                        pass
        if not years:
            return ""
        low = min(years)
        high = max(years)
        return f"{low}" if low == high else f"{low}–{high}"

    def draw_card(
        self,
        image: Image.Image,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        item: dict,
        card_width: int,
        card_height: int,
        accent: str,
        context: LayoutContext,
    ) -> None:
        card_style = context.style.get("card")
        if card_style == "runtime_list":
            self.draw_runtime_list_card(image, draw, x, y, item, card_width, card_height, accent, context)
            return
        if card_style == "runtime_grid":
            self.draw_runtime_grid_card(image, draw, x, y, item, card_width, card_height, accent, context)
            return
        if card_style == "runtime_showcase":
            self.draw_runtime_showcase_card(image, draw, x, y, item, card_width, card_height, accent, context)
            return
        if card_style == "runtime_vehicle_grid":
            self.draw_runtime_vehicle_grid_card(image, draw, x, y, item, card_width, card_height, accent, context)
            return
        if card_style in {"automotive", "editorial", "corporate", "axion_premium"}:
            self.draw_mockup_product_card(image, draw, x, y, item, card_width, card_height, accent, context)
            return
        dense = False
        if card_style == "compact":
            radius, border, fill, bar_width = 6, "#94A3B8", "#F8FAFC", 6
        elif card_style == "executive":
            radius, border, fill, bar_width = 3, "#E5E7EB", "#FFFFFF", 0
        elif card_style == "corporate":
            radius, border, fill, bar_width = 9, "#BFDBFE", "#FFFFFF", 5
        elif card_style == "automotive":
            radius, border, fill, bar_width = 12, "#CBD5E1", "#FFFFFF", 9
        elif card_style == "editorial":
            radius, border, fill, bar_width = 18, "#D8E0EA", "#FFFFFF", 0
        else:
            radius, border, fill, bar_width = 14, "#DDE5EF", "#FFFFFF", 8

        if card_style == "editorial":
            draw.rounded_rectangle(
                (
                    x + context.visual.layout.card_shadow_dx,
                    y + context.visual.layout.card_shadow_dy,
                    x + card_width + context.visual.layout.card_shadow_dx,
                    y + card_height + context.visual.layout.card_shadow_dy,
                ),
                radius=radius,
                fill=context.visual.surface.shadow,
            )
        draw.rounded_rectangle(
            (x, y, x + card_width, y + card_height),
            radius=radius,
            fill=fill,
            outline=border,
            width=1,
        )
        if bar_width:
            draw.rectangle((x, y, x + bar_width, y + card_height), fill=accent)
        if card_style == "automotive":
            draw.polygon(
                [(x + card_width - 68, y), (x + card_width, y), (x + card_width, y + 68)],
                fill=self.engine._lighten(accent, 0.78),
            )
        if card_style == "corporate":
            draw.rectangle((x, y, x + card_width, y + 4), fill=accent)

        show_brand = self._composition_flag(context, "pdf_show_brand", True)
        show_code = self._composition_flag(context, "pdf_show_code", True)
        show_application = self._composition_flag(context, "pdf_show_application", True)
        show_price = self._composition_flag(context, "pdf_show_price", True)
        show_product_image = self._composition_flag(context, "pdf_show_product_image", True)
        show_vehicle_on_product = self._composition_flag(context, "pdf_show_vehicle_on_product", False)

        brand = self.engine._brand_label(str(item.get("brand") or "")) if show_brand else ""
        if brand:
            pill_fill = accent if card_style == "compact" else "#EEF4FF"
            pill_text = "#FFFFFF" if card_style == "compact" else accent
            pill_right = min(x + card_width - 12, x + 108)
            draw.rounded_rectangle(
                (x + 16, y + 12, pill_right, y + 36),
                radius=7,
                fill=pill_fill,
            )
            draw.text(
                (x + 24, y + 17),
                brand,
                fill=pill_text,
                font=self.engine.font_tiny,
            )

        inner_x = x + context.visual.layout.card_padding_x
        inner_w = card_width - context.visual.layout.card_padding_x * 2
        image_top = y + 42
        if show_product_image:
            image_bottom = y + int(card_height * 0.66)
            image_bottom = max(image_top + 150, min(y + card_height - 118, image_bottom))
            image_strategy = self._composition_strategy(context, "pdf_composition_product_image_strategy")
            image_path = "" if image_strategy == "none" else item.get("image_path", "")
            self.draw_product_image(
                image,
                draw,
                (inner_x, image_top, inner_x + inner_w, image_bottom),
                image_path,
            )
            content_y = image_bottom + 10
        else:
            image_bottom = image_top
            content_y = y + 46

        code = str(item.get("code") or "SEM CODIGO").strip().upper()
        if show_code:
            self.engine._draw_wrapped_limited(
                draw,
                f"COD: {code}",
                inner_x,
                content_y,
                inner_w,
                2,
                self.engine.font_code,
                accent,
            line_h=22,
            )
            content_y += 34

        vehicle_label = str(item.get("vehicle") or item.get("vehicle_name") or "").strip().upper()
        if show_vehicle_on_product and vehicle_label:
            self.engine._draw_wrapped_limited(
                draw,
                vehicle_label,
                inner_x,
                content_y,
                inner_w,
                1,
                self.engine.font_small,
                context.tokens.muted,
                line_h=14,
            )
            content_y += 18

        description = str(item.get("description") or "").strip().upper() if show_application else ""
        show_oem = self._composition_flag(context, "pdf_show_manufacturer_code", True)
        manufacturer = str(item.get("manufacturer_code") or "").strip().upper() if show_oem else ""

        description_y = content_y
        manufacturer_y = y + card_height - (28 if manufacturer else 18)
        line_height = 13
        available_lines = max(3, (manufacturer_y - 8 - description_y) // line_height)
        max_lines = min(6, available_lines)

        self.engine._draw_wrapped_limited(
            draw,
            description,
            inner_x,
            description_y,
            inner_w,
            max_lines,
            self.engine.font_description,
            context.tokens.text,
            line_h=line_height,
        )

        price = str(item.get("price") or item.get("sale_price") or "").strip()
        if show_price and price:
            price_text = price if price.upper().startswith("R$") else f"R$ {price}"
            price_font = self.engine._fit_font(draw, price_text, inner_w, 20, 12, bold=True)
            price_box = draw.textbbox((0, 0), price_text, font=price_font)
            draw.text(
                (inner_x + inner_w - (price_box[2] - price_box[0]), y + card_height - 50),
                price_text,
                fill=accent,
                font=price_font,
            )

        if manufacturer:
            line_y = manufacturer_y - 8
            draw.line((inner_x, line_y, inner_x + inner_w, line_y), fill=context.visual.surface.border_soft, width=1)
            self.engine._draw_wrapped_limited(
                draw,
                f"FAB: {manufacturer}",
                inner_x,
                manufacturer_y,
                inner_w,
                2,
                self.engine.font_manufacturer,
                context.tokens.muted,
                line_h=11,
            )



    def draw_runtime_list_card(
        self,
        image: Image.Image,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        item: dict,
        card_width: int,
        card_height: int,
        accent: str,
        context: LayoutContext,
    ) -> None:
        show_brand = self._composition_flag(context, "pdf_show_brand", True)
        show_code = self._composition_flag(context, "pdf_show_code", True)
        show_application = self._composition_flag(context, "pdf_show_application", True)
        show_price = self._composition_flag(context, "pdf_show_price", True)
        show_product_image = self._composition_flag(context, "pdf_show_product_image", True)
        show_vehicle = self._composition_flag(context, "pdf_show_vehicle_on_product", False)

        draw.rounded_rectangle(
            (x, y, x + card_width, y + card_height),
            radius=10,
            fill="#FFFFFF",
            outline="#DCE5F2",
            width=1,
        )
        draw.rectangle((x, y, x + 9, y + card_height), fill=accent)

        content_x = x + 24
        if show_product_image:
            image_box = (x + 24, y + 18, x + 150, y + card_height - 18)
            image_strategy = self._composition_strategy(context, "pdf_composition_product_image_strategy")
            image_path = "" if image_strategy == "none" else str(item.get("image_path") or "")
            self.draw_product_image(image, draw, image_box, image_path)
            content_x = x + 166

        right_x = x + card_width - 210
        text_w = max(180, right_x - content_x - 18)
        code = str(item.get("code") or "SEM CODIGO").strip().upper()
        title = f"COD: {code}" if show_code else str(item.get("description") or "PRODUTO").strip().upper()[:42]
        title_font = self.engine._fit_font(draw, title, text_w, 22, 13, bold=True)
        self.engine._draw_text_fit(draw, title, content_x, y + 20, text_w, title_font, accent)

        meta_y = y + 49
        if show_brand:
            brand = self.engine._brand_label(str(item.get("brand") or ""))
            if brand:
                draw.rounded_rectangle((content_x, meta_y, content_x + 112, meta_y + 24), radius=7, fill="#EEF4FF")
                draw.text((content_x + 10, meta_y + 5), brand, fill=accent, font=self.engine.font_tiny)
                meta_y += 30

        if show_vehicle:
            vehicle_label = str(item.get("vehicle") or item.get("vehicle_name") or "").strip().upper()
            if vehicle_label:
                self.engine._draw_wrapped_limited(
                    draw,
                    vehicle_label,
                    content_x,
                    meta_y,
                    text_w,
                    1,
                    self.engine.font_small,
                    context.tokens.muted,
                    line_h=14,
                )
                meta_y += 17

        if show_application:
            description = str(item.get("description") or "").strip().upper()
            self.engine._draw_wrapped_limited(
                draw,
                description,
                content_x,
                meta_y,
                text_w,
                3,
                self.engine.font_description,
                context.tokens.text,
                line_h=14,
            )

        show_oem = self._composition_flag(context, "pdf_show_manufacturer_code", True)
        manufacturer = str(item.get("manufacturer_code") or "").strip().upper() if show_oem else ""
        if manufacturer:
            self.engine._draw_wrapped_limited(
                draw,
                f"FAB: {manufacturer}",
                content_x,
                y + card_height - 28,
                text_w,
                1,
                self.engine.font_manufacturer,
                context.tokens.muted,
                line_h=11,
            )

        price = str(item.get("price") or item.get("sale_price") or "").strip()
        if show_price and price:
            price_text = price if price.upper().startswith("R$") else f"R$ {price}"
            price_font = self.engine._fit_font(draw, price_text, 180, 24, 13, bold=True)
            price_box = draw.textbbox((0, 0), price_text, font=price_font)
            draw.text(
                (x + card_width - 28 - (price_box[2] - price_box[0]), y + 28),
                price_text,
                fill=accent,
                font=price_font,
            )
            draw.text((x + card_width - 138, y + card_height - 34), "PREÇO", fill=context.tokens.muted, font=self.engine.font_tiny)

    def draw_runtime_grid_card(
        self,
        image: Image.Image,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        item: dict,
        card_width: int,
        card_height: int,
        accent: str,
        context: LayoutContext,
    ) -> None:
        draw.rounded_rectangle((x, y, x + card_width, y + card_height), radius=8, fill="#FFFFFF", outline="#CBD5E1", width=1)
        draw.rectangle((x, y, x + card_width, y + 6), fill=accent)

        show_product_image = self._composition_flag(context, "pdf_show_product_image", True)
        show_code = self._composition_flag(context, "pdf_show_code", True)
        show_brand = self._composition_flag(context, "pdf_show_brand", True)
        show_application = self._composition_flag(context, "pdf_show_application", True)
        show_price = self._composition_flag(context, "pdf_show_price", True)

        inner_x = x + 12
        inner_w = card_width - 24
        content_y = y + 18
        if show_product_image:
            image_strategy = self._composition_strategy(context, "pdf_composition_product_image_strategy")
            image_path = "" if image_strategy == "none" else str(item.get("image_path") or "")
            self.draw_product_image(image, draw, (inner_x, y + 18, inner_x + inner_w, y + 126), image_path)
            content_y = y + 136

        if show_brand:
            brand = self.engine._brand_label(str(item.get("brand") or ""))
            if brand:
                draw.text((inner_x, content_y), brand, fill=accent, font=self.engine.font_tiny)
                content_y += 15

        if show_code:
            code = str(item.get("code") or "SEM CODIGO").strip().upper()
            self.engine._draw_wrapped_limited(draw, f"COD: {code}", inner_x, content_y, inner_w, 1, self.engine.font_code, context.tokens.text, line_h=18)
            content_y += 22

        if show_application:
            description = str(item.get("description") or "").strip().upper()
            self.engine._draw_wrapped_limited(draw, description, inner_x, content_y, inner_w, 3, self.engine.font_description, context.tokens.text, line_h=12)

        price = str(item.get("price") or item.get("sale_price") or "").strip()
        if show_price and price:
            price_text = price if price.upper().startswith("R$") else f"R$ {price}"
            price_font = self.engine._fit_font(draw, price_text, inner_w, 18, 11, bold=True)
            draw.text((inner_x, y + card_height - 27), price_text, fill=accent, font=price_font)

    def draw_runtime_showcase_card(
        self,
        image: Image.Image,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        item: dict,
        card_width: int,
        card_height: int,
        accent: str,
        context: LayoutContext,
    ) -> None:
        draw.rounded_rectangle((x + 7, y + 9, x + card_width + 7, y + card_height + 9), radius=22, fill="#D8E0EA")
        draw.rounded_rectangle((x, y, x + card_width, y + card_height), radius=22, fill="#FFFFFF", outline="#D8E0EA", width=1)
        draw.rectangle((x, y, x + card_width, y + 54), fill=self.engine._lighten(accent, 0.86))

        show_product_image = self._composition_flag(context, "pdf_show_product_image", True)
        show_code = self._composition_flag(context, "pdf_show_code", True)
        show_brand = self._composition_flag(context, "pdf_show_brand", True)
        show_application = self._composition_flag(context, "pdf_show_application", True)
        show_price = self._composition_flag(context, "pdf_show_price", True)

        inner_x = x + 24
        inner_w = card_width - 48
        header_text = self.engine._brand_label(str(item.get("brand") or "")) if show_brand else "DESTAQUE"
        draw.text((inner_x, y + 19), header_text or "DESTAQUE", fill=accent, font=self.engine.font_small)

        content_y = y + 64
        if show_product_image:
            image_strategy = self._composition_strategy(context, "pdf_composition_product_image_strategy")
            image_path = "" if image_strategy == "none" else str(item.get("image_path") or "")
            image_top = y + 66
            image_bottom = min(y + int(card_height * 0.56), y + card_height - 118)
            image_bottom = max(image_top + 96, image_bottom)
            self.draw_product_image(image, draw, (inner_x, image_top, inner_x + inner_w, image_bottom), image_path)
            content_y = image_bottom + 10

        if show_code:
            code = str(item.get("code") or "SEM CODIGO").strip().upper()
            self.engine._draw_wrapped_limited(draw, f"COD: {code}", inner_x, content_y, inner_w, 1, self.engine.font_code, accent, line_h=18)
            content_y += 24

        if show_application:
            description = str(item.get("description") or "").strip().upper()
            available_h = max(0, y + card_height - content_y - 56)
            max_lines = max(1, min(3, available_h // 13))
            self.engine._draw_wrapped_limited(draw, description, inner_x, content_y, inner_w, max_lines, self.engine.font_description, context.tokens.text, line_h=13)

        price = str(item.get("price") or item.get("sale_price") or "").strip()
        if show_price and price:
            price_text = price if price.upper().startswith("R$") else f"R$ {price}"
            price_font = self.engine._fit_font(draw, price_text, inner_w, 24, 13, bold=True)
            price_box = draw.textbbox((0, 0), price_text, font=price_font)
            draw.text((inner_x + inner_w - (price_box[2] - price_box[0]), y + card_height - 44), price_text, fill=accent, font=price_font)

    def draw_runtime_vehicle_grid_card(
        self,
        image: Image.Image,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        item: dict,
        card_width: int,
        card_height: int,
        accent: str,
        context: LayoutContext,
    ) -> None:
        self.draw_mockup_product_card(image, draw, x, y, item, card_width, card_height, accent, context)


    def draw_mockup_product_card(
        self,
        image: Image.Image,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        item: dict,
        card_width: int,
        card_height: int,
        accent: str,
        context: LayoutContext,
    ) -> None:
        """AXION V10 premium catalogue card shared by Preview and PDF."""
        radius = context.visual.layout.card_radius
        column_scale = max(0.72, min(1.10, float(context.style.get("column_scale") or (card_width / 475) ** 0.22)))
        pad_x = max(9, int(round(context.visual.layout.card_padding_x * column_scale)))
        draw.rounded_rectangle(
            (
                x + context.visual.layout.card_shadow_dx,
                y + context.visual.layout.card_shadow_dy,
                x + card_width + context.visual.layout.card_shadow_dx,
                y + card_height + context.visual.layout.card_shadow_dy,
            ),
            radius=radius,
            fill=self._shadow_color(context),
        )
        draw.rounded_rectangle(
            (x + 1, y + 1, x + card_width + 1, y + card_height + 1),
            radius=radius,
            fill="#E7EEF6",
        )
        draw.rounded_rectangle(
            (x, y, x + card_width, y + card_height),
            radius=radius,
            fill=self._surface_fill(context),
            outline=self._border_color(context),
            width=1,
        )
        draw.rounded_rectangle(
            (x + 1, y + 1, x + card_width - 1, y + card_height - 1),
            radius=max(3, radius - 2),
            outline="#FFFFFF",
            width=1,
        )
        draw.rectangle((x, y, x + context.visual.layout.card_bar_width, y + card_height), fill=accent)
        draw.rectangle((x + context.visual.layout.card_bar_width, y, x + card_width - 1, y + 3), fill="#F8FBFF")

        show_product_image = self._composition_flag(context, "pdf_show_product_image", True)
        show_code = self._composition_flag(context, "pdf_show_code", True)
        show_application = self._composition_flag(context, "pdf_show_application", True)
        show_oem = self._composition_flag(context, "pdf_show_manufacturer_code", True)
        show_brand = self._composition_flag(context, "pdf_show_brand", True)

        inner_x = x + pad_x
        inner_w = card_width - pad_x * 2
        content_y = y + max(8, int(round(context.visual.layout.card_padding_top * column_scale)))

        brand = self.engine._brand_label(str(item.get("brand") or "")) if show_brand else ""
        category = str(item.get("category") or "").strip().upper()
        label = (brand or category or "PECAS").upper()
        label_font = self.engine._fit_font(draw, label, max(72, inner_w // 2), max(10, int(11 * column_scale)), 8, bold=True)
        label = self.engine._ellipsize(draw, label, max(72, inner_w // 2), label_font)
        draw.text((inner_x, content_y), label, fill=accent, font=label_font)
        if category and brand and category != brand.upper():
            category_text = self.engine._ellipsize(draw, category, max(90, inner_w // 2), self.engine.font_tiny)
            category_box = draw.textbbox((0, 0), category_text, font=self.engine.font_tiny)
            draw.text(
                (inner_x + inner_w - (category_box[2] - category_box[0]), content_y),
                category_text,
                fill=context.visual.surface.ink_muted,
                font=self.engine.font_tiny,
            )
        content_y += max(15, int(round(18 * column_scale)))

        image_ratio = float(context.style.get("card_image_ratio") or 0.61)
        image_h = min(
            max(136, int(card_height - 112 * column_scale)),
            max(126, int(card_height * image_ratio)),
        )
        if show_product_image:
            image_strategy = self._composition_strategy(context, "pdf_composition_product_image_strategy")
            image_path = "" if image_strategy == "none" else str(item.get("image_path") or "")
            draw.rounded_rectangle(
                (inner_x, content_y + image_h - 8, inner_x + inner_w, content_y + image_h + 3),
                radius=6,
                fill="#EEF3F8",
            )
            self.draw_product_image(
                image,
                draw,
                (inner_x, content_y, inner_x + inner_w, content_y + image_h),
                image_path,
                framed=False,
            )
            content_y += image_h + 8

        description = str(item.get("description") or "").strip().upper() if show_application else ""
        if description:
            meta_reserved = max(48, int(round(54 * column_scale))) if show_code else max(24, int(round(28 * column_scale)))
            available_h = max(28, y + card_height - meta_reserved - content_y)
            max_lines = max(1, min(2, available_h // context.visual.typography.card_line_height))
            title_font = self.engine._fit_font(
                draw,
                description,
                inner_w,
                max(11, int(round(context.visual.typography.card_title_max * column_scale))),
                context.visual.typography.card_title_min,
                bold=True,
            )
            self.engine._draw_wrapped_limited(
                draw,
                description,
                inner_x,
                content_y,
                inner_w,
                max_lines,
                title_font,
                context.visual.surface.ink,
                line_h=context.visual.typography.card_line_height,
            )

        meta_y = y + card_height - max(48, int(round(54 * column_scale)))
        draw.line((inner_x, meta_y - 10, inner_x + inner_w, meta_y - 10), fill=context.visual.surface.border_soft, width=1)
        if show_code:
            code = str(item.get("code") or "SEM CODIGO").strip().upper()
            code_text = f"COD: {code}"
            code_font = self.engine._fit_font(draw, code_text, inner_w, max(12, int(round(18 * column_scale))), 9, bold=True)
            self.engine._draw_text_fit(
                draw,
                code_text,
                inner_x,
                meta_y,
                inner_w,
                code_font,
                context.visual.surface.ink,
            )
            meta_y += 21

        manufacturer = str(item.get("manufacturer_code") or "").strip().upper() if show_oem else ""
        if manufacturer:
            oem_text = f"OEM: {manufacturer}"
            oem_font = self.engine._fit_font(draw, oem_text, inner_w, max(9, int(round(10 * column_scale))), 7, bold=True)
            self.engine._draw_text_fit(
                draw,
                oem_text,
                inner_x,
                meta_y,
                inner_w,
                oem_font,
                context.visual.surface.ink_muted,
            )


    def draw_product_image(
        self,
        image: Image.Image,
        draw: ImageDraw.ImageDraw,
        box: tuple[int, int, int, int],
        image_path: str,
        framed: bool = True,
    ) -> None:
        x1, y1, x2, y2 = [int(value) for value in box]
        if x2 <= x1 + 1 or y2 <= y1 + 1:
            return
        box = (x1, y1, x2, y2)
        if framed:
            draw.rounded_rectangle(box, radius=12, fill="#FFFFFF", outline="#EEF2F7")
        path = Path(str(image_path)) if image_path else None
        if path and path.exists() and path.is_file():
            try:
                inset = 4 if framed else 0
                target = (max(1, x2 - x1 - inset * 2), max(1, y2 - y1 - inset * 2))
                product = self.engine._prepare_product_image(path, target)
                canvas = Image.new("RGBA", (x2 - x1, y2 - y1), (255, 255, 255, 0))
                canvas.alpha_composite(
                    product,
                    (
                        inset + (target[0] - product.width) // 2,
                        inset + (target[1] - product.height) // 2,
                    ),
                )
                if framed:
                    image.paste(Image.new("RGB", canvas.size, "#FFFFFF"), (x1, y1))
                image.paste(canvas.convert("RGB"), (x1, y1), canvas.split()[-1])
                return
            except (OSError, ValueError):
                pass
        label = "IMAGEM PENDENTE"
        label_box = draw.textbbox((0, 0), label, font=self.engine.font_tiny)
        draw.text(
            (
                x1 + ((x2 - x1) - (label_box[2] - label_box[0])) / 2,
                y1 + ((y2 - y1) - 12) / 2,
            ),
            label,
            fill="#94A3B8",
            font=self.engine.font_tiny,
        )

    def draw_footer(
        self,
        draw: ImageDraw.ImageDraw,
        page_index: int,
        total_pages: int,
        context: LayoutContext,
        accent: str,
        section: str,
    ) -> None:
        y = context.page.height - context.page.footer_height
        left, right = self.content_bounds(context, include_sidebar=True)
        footer_bottom = context.page.height - context.page.sheet_margin
        self._draw_vertical_gradient(draw, (left, y - 18, right, footer_bottom), "#FFFFFF", "#F7FAFD")
        rule_y = y - 2
        draw.line((left, rule_y - 1, right, rule_y - 1), fill="#F8FAFC", width=1)
        draw.line((left, rule_y, right, rule_y), fill="#CAD6E4", width=1)
        draw.rounded_rectangle((left, rule_y - 5, left + 198, rule_y + 2), radius=3, fill=accent)
        draw.rectangle((left + 198, rule_y - 5, left + 262, rule_y + 2), fill=context.tokens.danger)
        draw.rounded_rectangle((right - 132, rule_y - 5, right, rule_y + 2), radius=3, fill=context.tokens.secondary)
        draw.rounded_rectangle((right - 48, rule_y + 14, right, footer_bottom - 4), radius=5, fill=context.tokens.secondary)
        draw.rectangle((right - 132, rule_y + 11, right - 62, rule_y + 13), fill=context.visual.surface.rule)

        left_text = self._format_template(
            str(context.settings.get("pdf_footer_left") or context.settings.get("client_name") or context.document_title),
            page_index,
            total_pages,
            context,
        )[:72]
        center_text = self._format_template(
            str(context.settings.get("pdf_footer_center") or section or ""),
            page_index,
            total_pages,
            context,
        ).upper()[:42]
        right_text = self._format_template(
            str(context.settings.get("pdf_footer_right") or "{page} / {total_pages}"),
            page_index,
            total_pages,
            context,
        )
        left_font = self.engine._fit_font(draw, left_text.upper(), 470, 14, 10, bold=True)
        draw.text((left, y + 24), left_text.upper(), fill=context.tokens.text, font=left_font)

        if center_text:
            center_font = self.engine._fit_font(draw, center_text, 430, 13, 9, bold=True)
            center_box = draw.textbbox((0, 0), center_text, font=center_font)
            center_x = left + (right - left - (center_box[2] - center_box[0])) / 2
            draw.text((center_x, y + 26), center_text, fill=accent, font=center_font)

        page_font = self.engine._fit_font(draw, right_text, 180, 15, 10, bold=True)
        page_box = draw.textbbox((0, 0), right_text, font=page_font)
        pill_w = max(78, page_box[2] - page_box[0] + 26)
        pill_box = (right - pill_w, y + 18, right - 10, y + 46)
        draw.rounded_rectangle((pill_box[0] + 2, pill_box[1] + 2, pill_box[2] + 2, pill_box[3] + 2), radius=14, fill="#E6EEF7")
        draw.rounded_rectangle(pill_box, radius=14, fill="#FFFFFF", outline="#C9D5E4", width=1)
        draw.text(
            (pill_box[0] + (pill_w - (page_box[2] - page_box[0])) / 2 - 5, y + 25),
            right_text,
            fill=context.tokens.text,
            font=page_font,
        )

    @staticmethod
    def _format_template(
        template: str,
        page_index: int,
        total_pages: int,
        context: LayoutContext,
    ) -> str:
        client = str(context.settings.get("client_name") or context.document_title or "")
        values = {
            "{page}": str(page_index),
            "{total_pages}": str(total_pages),
            "{year}": str(date.today().year),
            "{client_name}": client,
        }
        text = str(template or "")
        for key, value in values.items():
            text = text.replace(key, value)
        return text
