from __future__ import annotations

import re

from axion.services.ai_visual.product_analyzer import ProductAnalysis, ProductAnalyzer


class AiVisualPromptBuilder:
    """Constrói prompts padronizados para o AXION Editor Visual.

    A AXION não gera a imagem aqui. Ela cria um prompt pronto para colar em
    qualquer IA externa, com padrão de catálogo automotivo premium.
    """

    PRODUCT_LAYOUTS = {
        "PARACHOQUE": "real vehicle in the upper area, front or rear bumper isolated below the vehicle, bumper large and centered",
        "PARACHOQUE DIANTEIRO": "real vehicle in the upper area, front bumper isolated below the vehicle, bumper large and centered",
        "PARACHOQUE TRASEIRO": "real vehicle in the upper area, rear bumper isolated below the vehicle, bumper large and centered",
        "FAROL": "real vehicle in the upper area, headlight pair or single headlight isolated below, product large and centered",
        "LANTERNA": "real vehicle in the upper area, tail light isolated below, product large and centered",
        "GRADE": "real vehicle in the upper area, front grille isolated below, product large and centered",
        "RETROVISOR": "real vehicle in the upper area, side mirror isolated below, product large and centered",
        "PARALAMA": "real vehicle in the upper area, fender isolated below, product large and centered",
        "CAPO": "real vehicle in the upper area, hood isolated below, product large and centered",
        "CAPÔ": "real vehicle in the upper area, hood isolated below, product large and centered",
        "PISANTE": "real vehicle in the upper area, side step isolated below, product large and centered",
        "MILHA": "real vehicle in the upper area, fog light isolated below, product large and centered",
        "PISCA": "real vehicle in the upper area, turn signal light isolated below, product large and centered",
        "MOLDURA": "real vehicle in the upper area, trim/molding isolated below, product large and centered",
    }

    MODE_SHOWCASE = "showcase"
    MODE_ISOLATED = "isolated"
    MODE_PAIR = "pair"
    MODE_OPPOSITE = "opposite"
    MODE_ENHANCE = "enhance"
    MODE_REMOVE_BACKGROUND = "remove_background"

    NEGATIVE_RULES = (
        "Negative rules: do not include text in the image, watermark, people, hands, packaging, fake logos, "
        "extra parts not requested, deformed geometry, wrong side orientation unless this mode explicitly requests it, "
        "incompatible vehicle, exaggerated tuning, polluted background, impossible perspective."
    )

    VEHICLE_REALISM_RULES = (
        "Vehicle authenticity block: official production vehicle, factory appearance, real production model, "
        "original body panels, original headlights, original grille, original tail lights, original proportions, "
        "original wheels, real factory badge/emblem only when naturally present, commercial automotive photography, "
        "studio quality, ultra realistic."
    )

    VEHICLE_NEGATIVE_RULES = (
        "Vehicle negative block: no tuning, no aftermarket styling, no body kit, no concept car, no fictional styling, "
        "no CGI appearance, no illustration, no futuristic render, no invented car, no modified car."
    )

    PRODUCT_CATALOG_RULES = (
        "Product catalog quality block: professional automotive catalog photography, studio lighting, high resolution, "
        "realistic material, exact replacement-part geometry, clean edges, accurate proportions, catalog-ready detail."
    )

    PREMIUM_QUALITY_RULES = (
        "Shared quality standard: premium commercial catalog result, professional automotive photography, high sharpness, "
        "improved studio lighting, clean material rendering, balanced contrast, ultra realistic finish, "
        "visually clean cutout/composition, reduced noise and compression artifacts."
    )

    BACKGROUND_RULES = (
        "Background block: clean white seamless studio background or transparent background when requested, "
        "soft natural shadows, no clutter, no watermark, no visible text."
    )

    LOGO_QUALITY_RULES = (
        "Logo quality block: official manufacturer logo, official branding, vector appearance, perfect edges, "
        "transparent background, centered, faithful to the manufacturer's visual identity."
    )

    LOGO_NEGATIVE_RULES = (
        "Logo negative block: no redesign, no artistic interpretation, no fake logo, no watermark, no background, "
        "no extra text, no generic font replacement."
    )

    @classmethod
    def build(
        cls,
        card: dict,
        use_existing_image: bool = False,
        mode: str = MODE_SHOWCASE,
        target_side: str | None = None,
        analysis: ProductAnalysis | None = None,
    ) -> str:
        code = cls._clean(card.get("code"))
        manufacturer = cls._clean(card.get("manufacturer_code"))
        description = cls._clean(card.get("description"))
        brand = cls._clean(card.get("brand"))
        automaker = cls._clean(card.get("automaker"))
        vehicle = cls._clean(card.get("vehicle"))
        category = cls._clean(card.get("category"))
        year_group = cls._clean(card.get("year_group"))
        analysis = analysis or ProductAnalyzer.analyze(card, has_image=use_existing_image)
        use_existing_image = bool(use_existing_image and analysis.has_reference)
        selected_mode = cls._normalize_mode(mode)
        product_type = analysis.product_type or cls._detect_product_type(description, category)
        context = cls._context_lines(
            code=code,
            manufacturer=manufacturer,
            description=description,
            brand=brand,
            automaker=automaker,
            vehicle=vehicle,
            category=category,
            year_group=year_group,
            product_type=product_type,
            analysis=analysis,
        )
        reference_instruction = cls._reference_instruction(use_existing_image, selected_mode)

        if selected_mode == cls.MODE_ISOLATED:
            lines = cls._isolated_lines(context, reference_instruction, use_existing_image, analysis)
        elif selected_mode == cls.MODE_PAIR:
            lines = cls._pair_lines(context, reference_instruction, use_existing_image, analysis)
        elif selected_mode == cls.MODE_OPPOSITE:
            lines = cls._opposite_lines(context, reference_instruction, use_existing_image, analysis, target_side)
        elif selected_mode == cls.MODE_ENHANCE:
            lines = cls._enhance_lines(context, reference_instruction, analysis)
        elif selected_mode == cls.MODE_REMOVE_BACKGROUND:
            lines = cls._remove_background_lines(context, reference_instruction, analysis)
        else:
            lines = cls._showcase_lines(context, reference_instruction, use_existing_image, analysis)

        return "\n".join(lines)[:3200]

    @classmethod
    def _context_lines(
        cls,
        *,
        code: str,
        manufacturer: str,
        description: str,
        brand: str,
        automaker: str,
        vehicle: str,
        category: str,
        year_group: str,
        product_type: str,
        analysis: ProductAnalysis,
    ) -> dict[str, str]:
        reference_year = cls._reference_year(year_group, description)
        vehicle_identity = " ".join(part for part in [automaker, vehicle] if part).strip()
        if not vehicle_identity:
            vehicle_identity = "compatible vehicle described by the application"
        vehicle_line = cls._vehicle_identity_with_reference(vehicle_identity, reference_year)
        product_line = description or category or product_type
        side_line = ""
        if analysis.side:
            side_line = f"Original side detected from description: {analysis.side}."
        metadata = []
        if brand:
            metadata.append(f"Aftermarket product brand reference: {brand}.")
        if manufacturer:
            metadata.append(f"Manufacturer/OEM/reference metadata: {manufacturer}.")
        if code:
            metadata.append(f"Internal reference metadata: {code}.")
        return {
            "vehicle_line": vehicle_line,
            "reference_year": reference_year,
            "target_year_line": cls._target_year_line(reference_year),
            "product_line": product_line,
            "product_type": product_type,
            "side_line": side_line,
            "metadata": "\n".join(metadata),
        }

    @classmethod
    def _showcase_lines(
        cls,
        context: dict[str, str],
        reference_instruction: str,
        use_existing_image: bool,
        analysis: ProductAnalysis,
    ) -> list[str]:
        layout = cls.PRODUCT_LAYOUTS.get(
            context["product_type"],
            "real vehicle in the upper area, product isolated below, product large and centered",
        )
        lines = [
            "Premium automotive parts catalog image.",
            reference_instruction,
            f"Vehicle: {context['vehicle_line']}.",
            context["target_year_line"],
            cls._vehicle_generation_note(context["reference_year"]),
            cls._vehicle_block(),
            f"Product: {context['product_line']}.",
            f"Product type: {context['product_type']}.",
            f"Layout: {layout}.",
            (
                "Showcase composition: the vehicle is visual context in the background or upper area; "
                "the replacement product is the large, sharp protagonist in the foreground/front area, following the attached visual reference composition when available. "
                "The product must remain separate from the vehicle, exactly like a professional automotive catalog. "
                "Do not make this only a close-up of the part installed on the vehicle. Do not hide the product inside the car. "
                "Never apply the part directly onto the vehicle in this mode."
            ),
            "Composition: commercial premium catalog layout, clean spacing, product large and immediately readable.",
            cls._product_catalog_block(),
            cls._background_block(),
            "Style: photorealistic commercial catalog, high detail, professional printed catalog quality.",
            "The product must be compatible with the vehicle and must visually match the described application.",
            cls._premium_quality_instruction(),
            cls._vehicle_negative_block(),
            cls.NEGATIVE_RULES,
        ]
        cls._append_side_and_metadata(lines, context, analysis)
        return lines

    @classmethod
    def _isolated_lines(
        cls,
        context: dict[str, str],
        reference_instruction: str,
        use_existing_image: bool,
        analysis: ProductAnalysis,
    ) -> list[str]:
        lines = [
            "Photorealistic isolated automotive replacement part catalog image.",
            reference_instruction,
            f"Product: {context['product_line']}.",
            f"Product type: {context['product_type']}.",
            f"Vehicle/application context: {context['vehicle_line']}.",
            "Generate only the part/product, centered, complete, uncropped, high sharpness, studio lighting.",
            "Preferred output: PNG with transparent background. Fallback only if transparency is unavailable: pure white or very light gray background.",
            cls._product_catalog_block(),
            cls._background_block(),
            "No car, no people, no hands, no packaging, no text, no watermark, no fake logos, no extra accessories.",
            "Do not invent tuning, exaggerated details or incompatible design elements.",
            cls._premium_quality_instruction(),
            cls.NEGATIVE_RULES,
        ]
        if use_existing_image:
            lines.append("Preserve the reference image geometry, finish, proportions and original side orientation while improving quality.")
        else:
            lines.append("Use the product description as the main source; use vehicle, year, automaker and category only as compatibility context.")
        cls._append_side_and_metadata(lines, context, analysis)
        return lines

    @classmethod
    def _pair_lines(
        cls,
        context: dict[str, str],
        reference_instruction: str,
        use_existing_image: bool,
        analysis: ProductAnalysis,
    ) -> list[str]:
        original = analysis.side or "one side"
        opposite = analysis.opposite_side or "opposite side"
        lines = [
            "Photorealistic automotive replacement part pair catalog image.",
            reference_instruction,
            f"Product: {context['product_line']}.",
            f"Vehicle/application context: {context['vehicle_line']}.",
            f"Pair request: generate the complete right + left pair. The original detected side is {original}; create the matching {opposite} side too.",
            "Show two matching pieces side by side, same scale, same angle, same lighting, same finish, visually symmetric.",
            "Preferred output: PNG with transparent background. Fallback only if transparency is unavailable: pure white or very light gray background.",
            cls._product_catalog_block(),
            cls._background_block(),
            "No car, no people, no hands, no packaging, no text, no watermark, no unrelated pieces.",
            "Do not crop either part and do not show only one part.",
            cls._premium_quality_instruction(),
            cls.NEGATIVE_RULES,
        ]
        if use_existing_image:
            lines.append("Use the provided product image as the strict reference for the existing side, then generate the matching opposite side.")
        cls._append_side_and_metadata(lines, context, analysis)
        return lines

    @classmethod
    def _opposite_lines(
        cls,
        context: dict[str, str],
        reference_instruction: str,
        use_existing_image: bool,
        analysis: ProductAnalysis,
        target_side: str | None,
    ) -> list[str]:
        requested_side = cls._clean(target_side) or analysis.opposite_side or "opposite side"
        lines = [
            "Photorealistic isolated automotive replacement part catalog image.",
            reference_instruction,
            f"Product: {context['product_line']}.",
            f"Vehicle/application context: {context['vehicle_line']}.",
            f"Opposite side request: generate only the {requested_side} side version of this product.",
            "Change only the side orientation. Preserve model, year, category, material, finish, style, proportions and visual quality.",
            "Preferred output: PNG with transparent background. Fallback only if transparency is unavailable: pure white or very light gray background.",
            cls._product_catalog_block(),
            cls._background_block(),
            "Do not generate a pair in this mode. Show one product only.",
            cls._premium_quality_instruction(),
            cls.NEGATIVE_RULES,
        ]
        if use_existing_image:
            lines.append("Use the provided product image as strict reference and mirror/adapt it correctly for the requested opposite side.")
        cls._append_side_and_metadata(lines, context, analysis)
        return lines

    @classmethod
    def _enhance_lines(
        cls,
        context: dict[str, str],
        reference_instruction: str,
        analysis: ProductAnalysis,
    ) -> list[str]:
        lines = [
            "Improve the provided automotive product image without changing the product.",
            reference_instruction,
            f"Product: {context['product_line']}.",
            "Preserve the exact part, side orientation, geometry, proportions, mounting points, material and finish.",
            "Improve sharpness, studio lighting, contrast and catalog consistency. Remove noise and compression artifacts.",
            "Prefer transparent background or a clean catalog background.",
            cls._product_catalog_block(),
            cls._background_block(),
            "Do not redesign, replace, mirror, crop, stretch or add details to the product.",
            cls._premium_quality_instruction(),
            cls.NEGATIVE_RULES,
        ]
        cls._append_side_and_metadata(lines, context, analysis)
        return lines

    @classmethod
    def _remove_background_lines(
        cls,
        context: dict[str, str],
        reference_instruction: str,
        analysis: ProductAnalysis,
    ) -> list[str]:
        lines = [
            "Create a transparent-background cutout of the provided automotive product image.",
            reference_instruction,
            f"Product: {context['product_line']}.",
            "Keep the product exactly the same: geometry, side orientation, proportions, material, finish and visible details.",
            "Clean precise cutout, transparent background, no heavy shadow, no white fringe, no outline artifacts.",
            cls._product_catalog_block(),
            "Do not alter, redraw, mirror, recolor, crop or add anything to the part.",
            cls._premium_quality_instruction(),
            cls.NEGATIVE_RULES,
        ]
        cls._append_side_and_metadata(lines, context, analysis)
        return lines

    @classmethod
    def _append_side_and_metadata(cls, lines: list[str], context: dict[str, str], analysis: ProductAnalysis) -> None:
        if analysis.side == ProductAnalyzer.RIGHT_SIDE:
            lines.append("Side rule: original product side is RIGHT. Do not accidentally generate the left side unless this mode requests it.")
        elif analysis.side == ProductAnalyzer.LEFT_SIDE:
            lines.append("Side rule: original product side is LEFT. Do not accidentally generate the right side unless this mode requests it.")
        if context["metadata"]:
            lines.append(context["metadata"])

    @classmethod
    def _premium_quality_instruction(cls) -> str:
        return cls.PREMIUM_QUALITY_RULES

    @classmethod
    def _vehicle_block(cls) -> str:
        return cls.VEHICLE_REALISM_RULES

    @classmethod
    def _vehicle_negative_block(cls) -> str:
        return cls.VEHICLE_NEGATIVE_RULES

    @classmethod
    def _product_catalog_block(cls) -> str:
        return cls.PRODUCT_CATALOG_RULES

    @classmethod
    def _background_block(cls) -> str:
        return cls.BACKGROUND_RULES

    @classmethod
    def _reference_instruction(cls, use_existing_image: bool, mode: str) -> str:
        if not use_existing_image:
            return "Generate from the product description and vehicle application only; no product image reference is available."
        if mode in {cls.MODE_ENHANCE, cls.MODE_REMOVE_BACKGROUND}:
            return "Use the provided product image as the mandatory source image."
        return "Use the provided product image as strict visual reference for shape, proportions, side orientation, mounting points, material texture and finish."

    @classmethod
    def _normalize_mode(cls, mode: str | None) -> str:
        normalized = cls._clean(mode).lower()
        aliases = {
            "produto_isolado": cls.MODE_ISOLATED,
            "isolado": cls.MODE_ISOLATED,
            "isolated": cls.MODE_ISOLATED,
            "pair": cls.MODE_PAIR,
            "par": cls.MODE_PAIR,
            "kit": cls.MODE_PAIR,
            "__pair_kit__": cls.MODE_PAIR,
            "opposite": cls.MODE_OPPOSITE,
            "lado_oposto": cls.MODE_OPPOSITE,
            "enhance": cls.MODE_ENHANCE,
            "melhorar": cls.MODE_ENHANCE,
            "remove_background": cls.MODE_REMOVE_BACKGROUND,
            "remover_fundo": cls.MODE_REMOVE_BACKGROUND,
            "showcase": cls.MODE_SHOWCASE,
        }
        return aliases.get(normalized, cls.MODE_SHOWCASE)

    @classmethod
    def _detect_product_type(cls, description: str, category: str) -> str:
        text = cls._normalize(f"{description} {category}")
        candidates = [
            "PARACHOQUE DIANTEIRO",
            "PARACHOQUE TRASEIRO",
            "PARACHOQUE",
            "FAROL",
            "LANTERNA",
            "RETROVISOR",
            "PARALAMA",
            "GRADE",
            "CAPO",
            "CAPÔ",
            "PISANTE",
            "MILHA",
            "PISCA",
            "MOLDURA",
        ]
        for candidate in candidates:
            if cls._normalize(candidate) in text:
                return candidate
        words = re.findall(r"[A-Z0-9]+", text)
        return words[0] if words else "AUTOPECA"

    @classmethod
    def _side_instruction(cls, description: str) -> str:
        text = cls._normalize(description)
        if re.search(r"\b(DIREITO|DIREITA|DIR|LD|RH|RIGHT)\b", text):
            return "Side rule: generate the RIGHT side product only. Do not accidentally generate the left side."
        if re.search(r"\b(ESQUERDO|ESQUERDA|ESQ|LE|LH|LEFT)\b", text):
            return "Side rule: generate the LEFT side product only. Do not accidentally generate the right side."
        return ""

    @classmethod
    def _reference_year(cls, *values: object) -> str:
        """Return the global target model year or the latest-generation fallback.

        Global priority:
        1. year range: use the final year in the informed range;
        2. single year: use that exact year;
        3. unknown/empty year: fall back to latest official production generation.
        """

        year_groups = [cls._clean(value) for value in values if cls._clean(value)]
        for value in year_groups:
            years = cls._valid_years(value)
            if len(years) >= 2:
                return years[-1]
        for value in year_groups:
            years = cls._valid_years(value)
            if len(years) == 1:
                return years[0]
        return "Latest official production generation"

    @staticmethod
    def _valid_years(value: object) -> list[str]:
        return re.findall(r"(?:19|20)\d{2}", str(value or ""))

    @classmethod
    def _vehicle_identity_with_reference(cls, vehicle_identity: str, reference_year: str) -> str:
        vehicle_identity = cls._clean(vehicle_identity)
        reference_year = cls._clean(reference_year) or "Latest official production generation"
        if not vehicle_identity:
            return reference_year
        if re.fullmatch(r"(?:19|20)\d{2}", reference_year):
            return vehicle_identity
        return f"{vehicle_identity} - {reference_year}"

    @classmethod
    def _target_year_line(cls, reference_year: str) -> str:
        reference_year = cls._clean(reference_year)
        if re.fullmatch(r"(?:19|20)\d{2}", reference_year):
            return f"Target model year: {reference_year}."
        return "Target model year: not informed."

    @classmethod
    def _vehicle_generation_note(cls, reference_year: str) -> str:
        if re.fullmatch(r"(?:19|20)\d{2}", cls._clean(reference_year)):
            return (
                f"Use the official {reference_year} production model as the visual reference. "
                f"The vehicle generation must correspond to the official production vehicle sold during {reference_year}. "
                f"Match the exterior styling of the authentic production vehicle from {reference_year}. "
                "Do not use any newer generation. Do not use facelift versions released after this production range. "
                "Do not generate modern redesigns. Do not generate concept cars. Do not generate fictional versions."
            )
        return "Use the latest official production generation as the visual reference; do not use an older model."

    @classmethod
    def build_vehicle_prompt(cls, automaker: str | None, vehicle: str | None, year_group: str | None = None) -> str:
        """Prompt padrão para imagem hero de veículo no catálogo AXION.

        A saída é pensada para o painel lateral do Compositor: o usuário pode
        copiar, editar e colar em uma IA externa, depois importar a imagem
        validada manualmente.
        """

        brand = cls._clean(automaker) or "vehicle manufacturer"
        model = cls._clean(vehicle) or "vehicle model"
        reference_year = cls._reference_year(year_group, vehicle)
        vehicle_line = cls._vehicle_identity_with_reference(" ".join(part for part in [brand, model] if part), reference_year)
        return "\n".join(
            [
                "Premium automotive image for an auto parts catalog.",
                f"Vehicle: {vehicle_line}.",
                cls._target_year_line(reference_year),
                cls._vehicle_generation_note(reference_year),
                "Show the exact real production vehicle in front 3/4 view, slightly turned to the right.",
                cls._vehicle_block(),
                cls._background_block(),
                cls._premium_quality_instruction(),
                "Keep correct proportions, clean paint, high resolution, full vehicle visible, no text, no readable license plate, no people.",
                cls._vehicle_negative_block(),
                "Horizontal format, ready for a PDF catalog header.",
            ]
        )

    @classmethod
    def build_brand_logo_prompt(cls, brand: str | None) -> str:
        """Prompt padrão para obter logo de marca.

        Importante: a ferramenta externa deve respeitar direitos e políticas do
        provedor. O AXION armazena o resultado como asset configurável; não
        desenha texto simples como se fosse logotipo.
        """

        clean_brand = cls._clean(brand) or "automotive manufacturer"
        return "\n".join(
            [
                "Official manufacturer logo for a professional automotive catalog.",
                f"Brand: {clean_brand}.",
                cls.LOGO_QUALITY_RULES,
                "Use the official symbol, emblem or wordmark when permitted by the provider.",
                "Output should look like clean vector branding, high resolution, centered, ready for a PDF header.",
                cls.LOGO_NEGATIVE_RULES,
            ]
        )

    @staticmethod
    def _clean(value: object) -> str:
        return re.sub(r"\s+", " ", str(value or "").strip())

    @staticmethod
    def _normalize(value: str) -> str:
        return (
            value.upper()
            .replace("Á", "A")
            .replace("À", "A")
            .replace("Â", "A")
            .replace("Ã", "A")
            .replace("É", "E")
            .replace("Ê", "E")
            .replace("Í", "I")
            .replace("Ó", "O")
            .replace("Ô", "O")
            .replace("Õ", "O")
            .replace("Ú", "U")
            .replace("Ç", "C")
        )
