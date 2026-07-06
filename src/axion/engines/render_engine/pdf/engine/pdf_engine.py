from __future__ import annotations

from pathlib import Path

from PIL import (
    Image,
    ImageChops,
    ImageColor,
    ImageDraw,
    ImageEnhance,
    ImageFilter,
    ImageFont,
    ImageOps,
)

from axion.engines.theme_engine.design.registry import DESIGN_REGISTRY, DesignRegistry
from axion.engines.render_engine.pdf.engine.pdf_document import PageKind, PdfDocument, PdfPage
from axion.engines.render_engine.pdf.layouts.catalog_pages import CatalogPageLayout
from axion.engines.render_engine.pdf.layouts.special_pages import SpecialPageLayout


class PdfEngine:
    """Orquestra layouts AXION usando o mesmo pipeline para preview e PDF."""

    def __init__(self, registry: DesignRegistry | None = None) -> None:
        self.registry = registry or DESIGN_REGISTRY
        self.font_title = self._font(42, bold=True)
        self.font_section = self._font(30, bold=True)
        self.font_vehicle = self._font(24, bold=True)
        self.font_category = self._font(18, bold=True)
        self.font_code = self._font(22, bold=True)
        self.font_body = self._font(16)
        self.font_small = self._font(13)
        self.font_description = self._font(11)
        self.font_manufacturer = self._font(10)
        self.font_tiny = self._font(10)
        self.font_dense_code = self._font(12, bold=True)
        self._product_image_cache: dict[tuple[str, float, int, int], Image.Image] = {}
        self.catalog_layout = CatalogPageLayout(self, self.registry)
        self.special_layout = SpecialPageLayout(self, self.catalog_layout, self.registry)

    def render(self, document: PdfDocument, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        pages = self.render_preview_pages(document)
        first, rest = pages[0], pages[1:]
        first.save(
            output_path,
            "PDF",
            resolution=self._resolve_pdf_resolution(document.settings or {}),
            save_all=True,
            append_images=rest,
        )
        return output_path

    def render_preview_page(self, document: PdfDocument, page_index: int = 0) -> Image.Image:
        if not document.pages:
            return self.catalog_layout.render_empty(document.title)
        safe_index = max(0, min(int(page_index), len(document.pages) - 1))
        return self._render_document_page(
            document,
            document.pages[safe_index],
            safe_index + 1,
        )

    def render_preview_pages(
        self,
        document: PdfDocument,
        max_pages: int | None = None,
    ) -> list[Image.Image]:
        if not document.pages:
            return [self.catalog_layout.render_empty(document.title)]
        selected = document.pages[:max_pages] if max_pages else document.pages
        return [
            self._render_document_page(document, page, index)
            for index, page in enumerate(selected, start=1)
        ]

    def _render_document_page(
        self,
        document: PdfDocument,
        page: PdfPage,
        page_number: int,
    ) -> Image.Image:
        total_pages = len(document.pages)
        settings = document.settings or {}
        payload = page.payload or {}
        if page.kind == PageKind.COVER:
            return self.special_layout.render_cover(
                document.title,
                payload,
                settings,
                page_number,
                total_pages,
                document.columns,
            )
        if page.kind == PageKind.INSTITUTIONAL:
            return self.special_layout.render_institutional(
                document.title,
                payload,
                settings,
                page_number,
                total_pages,
                document.columns,
            )
        if page.kind == PageKind.BRANDS:
            return self.special_layout.render_brands(
                document.title,
                payload,
                settings,
                page_number,
                total_pages,
                document.columns,
            )
        if page.kind == PageKind.INDEX:
            return self.catalog_layout.render_index(
                document.title,
                list(payload.get("entries") or []),
                page_number,
                total_pages,
                document.columns,
                settings,
            )
        return self.catalog_layout.render_catalog(
            document.title,
            page.title,
            page.items,
            page_number,
            total_pages,
            document.columns,
            settings,
        )

    def _load_external_page(self, path: Path) -> Image.Image | None:
        suffix = path.suffix.lower()
        if suffix in {".png", ".jpg", ".jpeg", ".webp", ".jfif", ".bmp"}:
            try:
                with Image.open(path) as image:
                    return image.convert("RGB")
            except OSError:
                return None
        if suffix == ".pdf":
            try:
                import fitz

                with fitz.open(str(path)) as document:
                    if len(document) == 0:
                        return None
                    page = document.load_page(0)
                    pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                    return Image.frombytes(
                        "RGB",
                        (pixmap.width, pixmap.height),
                        pixmap.samples,
                    )
            except (ImportError, OSError, RuntimeError, ValueError):
                return None
        return None

    def _prepare_product_image(self, path: Path, target: tuple[int, int]) -> Image.Image:
        target = (max(1, int(target[0])), max(1, int(target[1])))
        try:
            mtime = path.stat().st_mtime
        except OSError:
            mtime = 0.0
        cache_key = (str(path.resolve()), float(mtime), target[0], target[1])
        cached = self._product_image_cache.get(cache_key)
        if cached is not None:
            return cached.copy()

        with Image.open(path) as source:
            product = source.convert("RGBA")

        product = self._autocrop_light_background(product)
        product = self._add_transparent_padding(product, padding_ratio=0.015)

        # Fit aggressively to the available area without distortion or cropping.
        fit_target = (max(1, int(target[0] * 0.985)), max(1, int(target[1] * 0.985)))
        product = ImageOps.contain(product, fit_target, Image.Resampling.LANCZOS)

        product = ImageEnhance.Contrast(product).enhance(1.05)
        product = product.filter(ImageFilter.UnsharpMask(radius=1.1, percent=105, threshold=3))

        if len(self._product_image_cache) > 512:
            self._product_image_cache.clear()
        self._product_image_cache[cache_key] = product.copy()
        return product

    @staticmethod
    @staticmethod
    def _autocrop_light_background(image: Image.Image) -> Image.Image:
        rgba = image.convert("RGBA")
        full_box = (0, 0, rgba.width, rgba.height)

        alpha_box = rgba.split()[-1].getbbox()
        if alpha_box and alpha_box != full_box:
            rgba = rgba.crop(alpha_box)

        try:
            gray = rgba.convert("L")
            corners = (
                gray.getpixel((0, 0)),
                gray.getpixel((max(0, gray.width - 1), 0)),
                gray.getpixel((0, max(0, gray.height - 1))),
                gray.getpixel((max(0, gray.width - 1), max(0, gray.height - 1))),
            )
            corner_luma = sum(corners) / len(corners)
            if corner_luma < 165:
                threshold = max(115, min(155, int(corner_luma + 60)))
                mask = gray.point(lambda value: 255 if value > threshold else 0)
                content_box = mask.getbbox()
                if content_box:
                    box_w = content_box[2] - content_box[0]
                    box_h = content_box[3] - content_box[1]
                    area_ratio = (box_w * box_h) / max(1, rgba.width * rgba.height)
                    if 0.02 < area_ratio < 0.92:
                        return rgba.crop(content_box)
        except (IndexError, ValueError):
            pass

        # Remove white/light canvas around products even when the file is JPG
        # or when transparency was lost before PDF generation.
        try:
            rgb = rgba.convert("RGB")
            background = Image.new("RGB", rgb.size, rgb.getpixel((0, 0)))
            diff = ImageChops.difference(rgb, background).convert("L")
            mask = diff.point(lambda value: 255 if value > 14 else 0)
            content_box = mask.getbbox()
            if content_box:
                rgba = rgba.crop(content_box)
        except (IndexError, ValueError):
            pass

        return rgba

    @staticmethod
    def _add_transparent_padding(image: Image.Image, padding_ratio: float = 0.04) -> Image.Image:
        rgba = image.convert("RGBA")
        pad_x = max(2, int(rgba.width * padding_ratio))
        pad_y = max(2, int(rgba.height * padding_ratio))
        canvas = Image.new("RGBA", (rgba.width + pad_x * 2, rgba.height + pad_y * 2), (255, 255, 255, 0))
        canvas.alpha_composite(rgba, (pad_x, pad_y))
        return canvas

    @staticmethod
    def _resolve_pdf_resolution(settings: dict) -> float:
        raw = (
            settings.get("pdf_dpi")
            or settings.get("dpi")
            or settings.get("pdf_resolution")
            or settings.get("export_dpi")
            or 300
        )
        label = str(raw).strip().upper()
        if "600" in label or "PREMIUM" in label:
            return 600.0
        if "300" in label or "IMPRESS" in label:
            return 300.0
        if "200" in label or "DIGITAL" in label:
            return 200.0
        try:
            value = float(raw)
        except (TypeError, ValueError):
            return 300.0
        return max(150.0, min(600.0, value))

    def _paste_logo_centered(
        self,
        image: Image.Image,
        logo_path: Path,
        box: tuple[int, int, int, int],
        padding: int = 8,
    ) -> bool:
        try:
            x1, y1, x2, y2 = box
            max_size = (
                max(1, x2 - x1 - padding * 2),
                max(1, y2 - y1 - padding * 2),
            )
            with Image.open(logo_path) as source:
                logo = self._crop_logo_canvas(source.convert("RGBA"))
            logo = ImageOps.contain(logo, max_size, Image.Resampling.LANCZOS)
            position = (
                x1 + ((x2 - x1) - logo.width) // 2,
                y1 + ((y2 - y1) - logo.height) // 2,
            )
            image.paste(logo.convert("RGB"), position, logo.split()[-1])
            return True
        except (OSError, ValueError):
            return False

    @staticmethod
    def _crop_logo_canvas(logo: Image.Image) -> Image.Image:
        rgba = logo.convert("RGBA")
        full_box = (0, 0, rgba.width, rgba.height)
        alpha_box = rgba.split()[-1].getbbox()
        if alpha_box and alpha_box != full_box:
            return rgba.crop(alpha_box)
        try:
            background = Image.new("RGBA", rgba.size, rgba.getpixel((0, 0)))
            content_box = ImageChops.difference(rgba, background).convert("RGB").getbbox()
            if content_box and content_box != full_box:
                return rgba.crop(content_box)
        except (IndexError, ValueError):
            pass
        return rgba

    @staticmethod
    def _lighten(color: str, amount: float = 0.25) -> str:
        raw = color.lstrip("#")
        try:
            red, green, blue = (
                int(raw[0:2], 16),
                int(raw[2:4], 16),
                int(raw[4:6], 16),
            )
        except (ValueError, IndexError):
            return color
        red = int(red + (255 - red) * amount)
        green = int(green + (255 - green) * amount)
        blue = int(blue + (255 - blue) * amount)
        return f"#{red:02X}{green:02X}{blue:02X}"

    @staticmethod
    def _blend_color(
        color_a: str,
        color_b: str,
        ratio: float,
    ) -> tuple[int, int, int]:
        ratio = max(0.0, min(1.0, float(ratio)))
        try:
            first = ImageColor.getrgb(color_a)
            second = ImageColor.getrgb(color_b)
        except ValueError:
            first, second = (3, 7, 18), (2, 6, 23)
        return tuple(
            int(first[index] + (second[index] - first[index]) * ratio)
            for index in range(3)
        )

    def _draw_wrapped_limited(
        self,
        draw: ImageDraw.ImageDraw,
        text: str,
        x: int,
        y: int,
        max_width: int,
        max_lines: int,
        font,
        fill: str,
        line_h: int = 16,
    ) -> int:
        if not text or max_lines <= 0:
            return 0
        words = str(text).replace("\n", " ").split()
        lines: list[str] = []
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            width = draw.textbbox((0, 0), candidate, font=font)[2]
            if width <= max_width or not current:
                current = candidate
            else:
                lines.append(current)
                current = word
                if len(lines) >= max_lines:
                    current = ""
                    break
        if current and len(lines) < max_lines:
            lines.append(current)

        # BUILD 4.3.6: no reticencias in product descriptions.
        # If the text is larger than the approved printable area, the card keeps
        # its fixed premium grid and simply prints the maximum safe visible lines.
        rendered = 0
        for index, line in enumerate(lines[:max_lines]):
            draw.text((x, y + index * line_h), line, fill=fill, font=font)
            rendered += 1
        return rendered

    def _fit_font(
        self,
        draw: ImageDraw.ImageDraw,
        text: str,
        max_width: int,
        start_size: int,
        min_size: int,
        bold: bool = False,
    ):
        for size in range(int(start_size), int(min_size) - 1, -1):
            font = self._font(size, bold=bold)
            if draw.textbbox((0, 0), str(text or ""), font=font)[2] <= max_width:
                return font
        return self._font(min_size, bold=bold)

    @staticmethod
    def _ellipsize(
        draw: ImageDraw.ImageDraw,
        text: str,
        max_width: int,
        font,
    ) -> str:
        value = str(text or "")
        if draw.textbbox((0, 0), value, font=font)[2] <= max_width:
            return value
        while value and draw.textbbox((0, 0), value + "...", font=font)[2] > max_width:
            value = value[:-1].rstrip()
        return (value + "...") if value else "..."

    def _draw_text_fit(
        self,
        draw: ImageDraw.ImageDraw,
        text: str,
        x: int,
        y: int,
        max_width: int,
        font,
        fill: str,
    ) -> None:
        draw.text((x, y), self._ellipsize(draw, text, max_width, font), fill=fill, font=font)

    @staticmethod
    def _font(
        size: int,
        bold: bool = False,
    ) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        candidates = (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
            if bold
            else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "C:/Windows/Fonts/segoeuib.ttf"
            if bold
            else "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arialbd.ttf"
            if bold
            else "C:/Windows/Fonts/arial.ttf",
        )
        for candidate in candidates:
            try:
                return ImageFont.truetype(candidate, size=size)
            except OSError:
                continue
        return ImageFont.load_default()

    @staticmethod
    @staticmethod
    def _brand_label(value: str) -> str:
        normalized = str(value or "").upper().strip()
        if "REVISAR" in normalized:
            return ""
        if "TYC" in normalized:
            return "TYC"
        if "RETOV" in normalized:
            return "RETOV"
        if "RIDA" in normalized:
            return "RIDA"
        if "Z" in normalized and "AUTO" in normalized:
            return "Z AUTO"
        return normalized[:9]
