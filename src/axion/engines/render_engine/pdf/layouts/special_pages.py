from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from axion.engines.theme_engine.design.registry import DESIGN_REGISTRY, DesignRegistry


class SpecialPageLayout:
    def __init__(self, engine, catalog_layout, registry: DesignRegistry | None = None) -> None:
        self.engine = engine
        self.catalog_layout = catalog_layout
        self.registry = registry or DESIGN_REGISTRY

    def render_cover(
        self,
        document_title: str,
        payload: dict,
        settings: dict,
        page_index: int,
        total_pages: int,
        columns: int,
    ) -> Image.Image:
        context = self.registry.layout_context(document_title, "CAPA", settings, columns)
        custom_cover = Path(str(settings.get("cover_custom_path") or ""))
        if custom_cover.is_file():
            image = self.engine._load_external_page(custom_cover)
            if image:
                return ImageOps.fit(
                    image.convert("RGB"),
                    context.page.size,
                    Image.Resampling.LANCZOS,
                    centering=(0.5, 0.5),
                )

        primary = context.tokens.primary
        secondary = context.tokens.secondary
        margin = context.page.margin
        client = str(settings.get("client_name") or document_title or "Cliente").upper()
        title = str(settings.get("cover_title") or settings.get("client_name") or document_title or "Catalogo").upper()[:48]
        subtitle = str(settings.get("cover_subtitle") or "CATALOGO COMERCIAL").upper()[:58]
        kicker = str(settings.get("cover_kicker") or subtitle).upper()[:58]
        support = str(
            settings.get("cover_support_text")
            or f"Catalogo comercial de {client.title()} com produtos organizados para consulta objetiva."
        )
        year = str(
            settings.get("cover_year")
            or settings.get("cover_indicator_year")
            or payload.get("year")
            or ""
        )
        footer = str(
            settings.get("client_footer_text")
            or settings.get("pdf_footer_left")
            or context.tokens.footer_text
        )
        highlights = [
            str(settings.get("cover_highlight_1") or "Organizacao clara"),
            str(settings.get("cover_highlight_2") or "Consulta objetiva"),
            str(settings.get("cover_highlight_3") or "Apresentacao premium"),
        ]

        dark_cover = str(context.style.get("header") or "") == "editorial"
        cover_bg = "#020304" if dark_cover else "#F5F5F5"
        cover_panel = "#080808" if dark_cover else "#FFFFFF"
        cover_text = "#F5F5F5" if dark_cover else context.tokens.text
        cover_muted = "#A1A1AA" if dark_cover else context.tokens.muted
        cover_line = "#1A1A1A" if dark_cover else "#E2E2E2"

        image = Image.new("RGB", context.page.size, cover_bg)
        draw = ImageDraw.Draw(image)
        if dark_cover:
            draw.ellipse((margin + 360, 90, margin + 900, 630), fill="#031428")
            draw.ellipse((margin + 460, 170, margin + 780, 490), fill="#062B52")
        else:
            draw.rectangle((0, 0, context.page.width, 28), fill=primary)
            draw.rectangle((0, 28, context.page.width, 170), fill="#FFFFFF")
            draw.line((margin, 170, context.page.width - margin, 170), fill=cover_line, width=2)

        logo_path = Path(str(settings.get("client_logo_path") or ""))
        if logo_path.is_file():
            self.engine._paste_logo_centered(image, logo_path, (margin, 56, margin + 360, 138), padding=2)
        else:
            client_font = self.engine._fit_font(draw, client, 360, 32, 18, bold=True)
            self.engine._draw_text_fit(draw, client, margin, 78, 360, client_font, cover_text)

        edition = str(settings.get("cover_edition_text") or year or "").upper()
        edition_box = draw.textbbox((0, 0), edition, font=self.engine.font_small)
        if edition:
            draw.text(
                (context.page.width - margin - (edition_box[2] - edition_box[0]), 82),
                edition,
                fill=cover_muted,
                font=self.engine.font_small,
            )

        draw.rectangle((margin, 330, margin + 8, 920), fill=primary)
        draw.text((margin + 42, 330), kicker, fill=primary, font=self.engine.font_vehicle)
        title_font = self.engine._fit_font(draw, title, 1160, 82, 46, bold=True)
        self.engine._draw_text_fit(draw, title, margin + 42, 410, 1160, title_font, cover_text)
        subtitle_font = self.engine._fit_font(draw, subtitle, 980, 34, 20, bold=True)
        self.engine._draw_text_fit(draw, subtitle, margin + 42, 545, 980, subtitle_font, cover_muted)
        self.engine._draw_wrapped_limited(
            draw,
            support,
            margin + 42,
            650,
            1040,
            3,
            self.engine._font(30),
            "#D7D7D7" if dark_cover else context.tokens.text,
            line_h=42,
        )

        indicator_values = [
            ("PRODUTOS", settings.get("cover_indicator_products") or f"{int(payload.get('products') or 0):03d}"),
            ("CATEGORIAS", settings.get("cover_indicator_categories") or f"{int(payload.get('categories') or 0):02d}"),
            ("MARCAS", settings.get("cover_indicator_brands") or f"{int(payload.get('brands') or 0):02d}"),
            ("ANO", year),
        ]
        card_width, card_height, gap = 302, 132, 24
        start_x = (context.page.width - (card_width * len(indicator_values) + gap * (len(indicator_values) - 1))) // 2
        cards_y = 1040
        for index, (heading, value) in enumerate(indicator_values):
            card_x = start_x + index * (card_width + gap)
            draw.rounded_rectangle(
                (card_x, cards_y, card_x + card_width, cards_y + card_height),
                radius=8,
                fill=cover_panel,
                outline=cover_line,
                width=1,
            )
            draw.rectangle((card_x, cards_y, card_x + 6, cards_y + card_height), fill=primary)
            draw.text((card_x + 28, cards_y + 24), heading, fill=cover_muted, font=self.engine.font_small)
            value_font = self.engine._fit_font(draw, str(value).upper(), card_width - 56, 40, 22, bold=True)
            self.engine._draw_text_fit(draw, str(value).upper(), card_x + 28, cards_y + 62, card_width - 56, value_font, cover_text)

        panel_y = 1360
        draw.rectangle((margin, panel_y, context.page.width - margin, panel_y + 430), fill=cover_panel)
        draw.line((margin, panel_y, context.page.width - margin, panel_y), fill=cover_line, width=1)
        draw.text((margin, panel_y + 62), "Destaques comerciais", fill=cover_text, font=self.engine.font_section)
        for index, text in enumerate(highlights):
            y = panel_y + 150 + index * 82
            draw.rounded_rectangle((margin, y, margin + 34, y + 34), radius=10, fill=primary)
            draw.text((margin + 54, y - 3), text, fill=cover_text, font=self.engine.font_vehicle)
        draw.text(
            (context.page.width - margin - 300, panel_y + 62),
            f"EDICAO {year}",
            fill=primary,
            font=self.engine.font_vehicle,
        )

        draw.rectangle((0, 1990, context.page.width, context.page.height), fill=secondary)
        draw.rectangle((0, 1990, context.page.width, 2000), fill=primary)
        draw.text((margin, 2058), client, fill="#FFFFFF", font=self.engine.font_vehicle)
        self.engine._draw_wrapped_limited(draw, footer, margin, 2108, 980, 2, self.engine.font_body, "#CBD5E1", line_h=28)
        draw.text(
            (context.page.width - margin - 420, 2070),
            str(settings.get("cover_footer_note") or subtitle).upper()[:44],
            fill="#94A3B8",
            font=self.engine.font_small,
        )
        page_label = f"EDICAO {page_index:02d}"
        page_box = draw.textbbox((0, 0), page_label, font=self.engine.font_small)
        draw.text(
            (context.page.width - margin - (page_box[2] - page_box[0]), 2236),
            page_label,
            fill="#94A3B8",
            font=self.engine.font_small,
        )
        return image

    def render_institutional(
        self,
        document_title: str,
        payload: dict,
        settings: dict,
        page_index: int,
        total_pages: int,
        columns: int,
    ) -> Image.Image:
        context = self.registry.layout_context(document_title, "INSTITUCIONAL", settings, columns)
        custom_page = Path(str(payload.get("path") or settings.get("institutional_custom_path") or ""))
        if custom_page.is_file():
            image = self.engine._load_external_page(custom_page)
            if image:
                return ImageOps.fit(
                    image.convert("RGB"),
                    context.page.size,
                    Image.Resampling.LANCZOS,
                    centering=(0.5, 0.5),
                )

        image = Image.new("RGB", context.page.size, context.tokens.paper)
        draw = ImageDraw.Draw(image)
        primary = context.tokens.primary
        secondary = context.tokens.secondary
        margin = context.page.margin
        client = str(settings.get("client_name") or document_title or "Cliente").upper()
        contact = str(settings.get("institutional_contact") or settings.get("client_footer_text") or "").strip()
        paragraph = str(
            settings.get("institutional_text")
            or (
                f"{client.title()} apresenta um catalogo organizado para consulta comercial, leitura rapida "
                "e selecao objetiva de produtos."
            )
        )

        self.catalog_layout.draw_page_background(draw, context)
        draw.rectangle((0, 0, context.page.width, 330), fill="#FFFFFF")
        draw.line((margin, 330, context.page.width - margin, 330), fill="#D8E2EE", width=2)
        draw.rectangle((margin, 104, margin + 10, 252), fill=primary)
        institutional_title = str(settings.get("institutional_title") or "INSTITUCIONAL").upper()
        draw.text((margin + 42, 100), institutional_title, fill=context.tokens.text, font=self.engine.font_title)
        self.engine._draw_text_fit(draw, client, margin + 42, 178, 1040, self.engine.font_section, context.tokens.muted)

        left_x = margin
        right_x = margin + 520
        right_width = context.page.width - margin - right_x
        draw.rounded_rectangle((left_x, 460, left_x + 420, 1650), radius=8, fill=secondary)
        draw.rectangle((left_x, 460, left_x + 12, 1650), fill=primary)
        side_title = str(settings.get("institutional_side_title") or client).upper()[:32]
        draw.text((left_x + 46, 524), side_title, fill="#FFFFFF", font=self.engine.font_vehicle)
        self.engine._draw_wrapped_limited(draw, client, left_x + 46, 588, 330, 3, self.engine.font_section, "#FFFFFF", line_h=40)

        stats = (
            ("Produtos", settings.get("cover_indicator_products") or f"{int(payload.get('products') or 0):03d} itens"),
            ("Categorias", settings.get("cover_indicator_categories") or f"{int(payload.get('categories') or 0):02d} grupos"),
            ("Marcas", settings.get("cover_indicator_brands") or f"{int(payload.get('brands') or 0):02d} marcas"),
        )
        for index, (heading, body) in enumerate(stats):
            y = 780 + index * 148
            draw.text((left_x + 46, y), heading.upper(), fill="#94A3B8", font=self.engine.font_small)
            draw.text((left_x + 46, y + 40), body, fill="#FFFFFF", font=self.engine.font_vehicle)

        if contact:
            draw.line((left_x + 46, 1290, left_x + 374, 1290), fill="#334155", width=2)
            draw.text((left_x + 46, 1340), "CONTATO", fill="#94A3B8", font=self.engine.font_small)
            self.engine._draw_wrapped_limited(draw, contact, left_x + 46, 1384, 330, 4, self.engine.font_body, "#FFFFFF", line_h=28)

        headline_1 = str(settings.get("institutional_headline_1") or "Consulta clara.").strip()
        headline_2 = str(settings.get("institutional_headline_2") or "Portfolio bem apresentado.").strip()
        draw.text((right_x, 465), headline_1, fill=context.tokens.text, font=self.engine.font_title)
        draw.text((right_x, 530), headline_2, fill=primary, font=self.engine.font_title)
        self.engine._draw_wrapped_limited(draw, paragraph, right_x, 640, right_width, 7, self.engine.font_body, context.tokens.text, line_h=34)
        draw.line((right_x, 900, right_x + right_width, 900), fill="#DDE7F3", width=2)

        features = (
            ("01", str(settings.get("institutional_feature_1_title") or "Organizacao por linha"), str(settings.get("institutional_feature_1_body") or "A leitura segue a estrutura definida no projeto para facilitar a consulta.")),
            ("02", str(settings.get("institutional_feature_2_title") or "Apresentacao editorial"), str(settings.get("institutional_feature_2_body") or "O material foi composto para envio, atendimento e demonstracao comercial.")),
            ("03", str(settings.get("institutional_feature_3_title") or "Dados centralizados"), str(settings.get("institutional_feature_3_body") or "Codigos, marcas, descricoes e imagens permanecem no mesmo fluxo de decisao.")),
        )
        for index, (number, heading, body) in enumerate(features):
            box_y = 980 + index * 250
            draw.rounded_rectangle((right_x, box_y, right_x + right_width, box_y + 190), radius=8, fill="#FFFFFF", outline="#D8E2EE", width=2)
            draw.rounded_rectangle((right_x + 30, box_y + 36, right_x + 102, box_y + 108), radius=6, fill=primary)
            draw.text((right_x + 51, box_y + 56), number, fill="#FFFFFF", font=self.engine.font_vehicle)
            draw.text((right_x + 132, box_y + 34), heading, fill=context.tokens.text, font=self.engine.font_vehicle)
            self.engine._draw_wrapped_limited(draw, body, right_x + 132, box_y + 88, right_width - 174, 3, self.engine.font_body, context.tokens.muted, line_h=29)

        draw.rounded_rectangle((right_x, 1780, right_x + right_width, 1950), radius=8, fill="#F0F6FF", outline="#C8DAF2", width=2)
        draw.rectangle((right_x, 1780, right_x + 12, 1950), fill=primary)
        draw.text((right_x + 42, 1820), str(settings.get("institutional_note_title") or "MATERIAL DO CLIENTE").upper()[:32], fill=context.tokens.text, font=self.engine.font_vehicle)
        self.engine._draw_wrapped_limited(
            draw,
            str(settings.get("institutional_note") or "Conteudo parametrizado a partir dos dados do projeto e pronto para revisao comercial."),
            right_x + 42,
            1872,
            right_width - 84,
            3,
            self.engine.font_body,
            context.tokens.muted,
            line_h=30,
        )
        self.catalog_layout.draw_footer(draw, page_index, total_pages, context, primary, "INSTITUCIONAL")
        return image

    def render_brands(
        self,
        document_title: str,
        payload: dict,
        settings: dict,
        page_index: int,
        total_pages: int,
        columns: int,
    ) -> Image.Image:
        context = self.registry.layout_context(document_title, "MARCAS", settings, columns)
        image = Image.new("RGB", context.page.size, context.tokens.paper)
        draw = ImageDraw.Draw(image)
        primary = context.tokens.primary
        self.catalog_layout.draw_page_background(draw, context)
        margin = context.page.margin

        draw.rectangle((0, 0, context.page.width, 330), fill="#FFFFFF")
        draw.line((margin, 330, context.page.width - margin, 330), fill="#D8E2EE", width=2)
        draw.rectangle((margin, 104, margin + 10, 252), fill=primary)
        heading = str(settings.get("brands_title") or "MARCAS").upper()
        if payload.get("continuation"):
            heading += f" / {payload.get('part', 2)}"
        draw.text((margin + 42, 98), heading, fill=context.tokens.text, font=self.engine.font_title)
        self.engine._draw_wrapped_limited(
            draw,
            str(settings.get("brands_support_text") or "Marcas agrupadas a partir dos dados do projeto."),
            margin + 42,
            178,
            980,
            2,
            self.engine.font_body,
            context.tokens.muted,
            line_h=32,
        )

        brands = list(payload.get("brands") or [])
        box_width = (context.page.width - 2 * margin - 44) // 2
        box_height = 270
        start_y = 430
        for index, (brand, count) in enumerate(brands):
            column = index % 2
            row = index // 2
            box_x = margin + column * (box_width + 44)
            box_y = start_y + row * (box_height + 26)
            color = self.registry.automaker_color(str(brand), primary, index=index)
            draw.rounded_rectangle((box_x, box_y, box_x + box_width, box_y + box_height), radius=8, fill="#FFFFFF", outline="#D8E2EE", width=2)
            draw.rectangle((box_x, box_y, box_x + 12, box_y + box_height), fill=color)
            monogram = str(brand).strip().upper()[:2] or "BR"
            draw.rounded_rectangle((box_x + 42, box_y + 44, box_x + 138, box_y + 140), radius=8, fill=color)
            monogram_font = self.engine._fit_font(draw, monogram, 78, 38, 22, bold=True)
            monogram_box = draw.textbbox((0, 0), monogram, font=monogram_font)
            draw.text(
                (
                    box_x + 90 - (monogram_box[2] - monogram_box[0]) / 2,
                    box_y + 90 - (monogram_box[3] - monogram_box[1]) / 2,
                ),
                monogram,
                fill="#FFFFFF",
                font=monogram_font,
            )
            name = str(brand).upper()
            name_font = self.engine._fit_font(draw, name, box_width - 220, 34, 20, bold=True)
            self.engine._draw_text_fit(draw, name, box_x + 170, box_y + 46, box_width - 220, name_font, context.tokens.text)
            count_text = str(settings.get("brands_count_template") or "{count} itens").replace("{count}", f"{int(count):03d}")
            draw.text((box_x + 170, box_y + 98), count_text, fill=color, font=self.engine.font_body)
            self.engine._draw_wrapped_limited(
                draw,
                str(settings.get("brands_card_note") or "Linha organizada para consulta e apresentacao."),
                box_x + 170,
                box_y + 144,
                box_width - 220,
                3,
                self.engine.font_body,
                context.tokens.muted,
                line_h=28,
            )
            draw.line((box_x + 42, box_y + 220, box_x + box_width - 42, box_y + 220), fill="#E5EAF2", width=2)
            draw.text((box_x + 42, box_y + 238), str(settings.get("brands_card_footer") or "CONSULTA / APRESENTACAO").upper()[:34], fill=color, font=self.engine.font_small)

        self.catalog_layout.draw_footer(draw, page_index, total_pages, context, primary, "MARCAS")
        return image
