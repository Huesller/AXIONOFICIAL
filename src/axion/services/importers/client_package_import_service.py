from __future__ import annotations

import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

from axion.engines.asset_engine import ImageEngine
from axion.core.models.product import Product
from axion.services.importers.excel_import_service import ExcelImportService


@dataclass(slots=True)
class ClientPackageResult:
    products: list[Product]
    excel_path: Path
    images_dir: Path | None
    copied_images: int
    missing_images: int
    review_products: int
    brands: list[str]


class ClientPackageImportService:
    """Importa pacote do cliente (.zip ou .xlsx) para dentro do projeto AXION."""

    IMAGE_EXTENSIONS = ImageEngine.EXTENSIONS

    def import_package(self, source_path: Path, project_dir: Path) -> ClientPackageResult:
        source_path = Path(source_path)
        import_dir = project_dir / "import"
        assets_dir = project_dir / "assets" / "products"
        import_dir.mkdir(parents=True, exist_ok=True)
        assets_dir.mkdir(parents=True, exist_ok=True)

        with tempfile.TemporaryDirectory(prefix="axion_import_") as tmp:
            tmp_path = Path(tmp)
            if source_path.suffix.lower() == ".zip":
                with zipfile.ZipFile(source_path) as zip_file:
                    zip_file.extractall(tmp_path)
            else:
                shutil.copy2(source_path, tmp_path / source_path.name)

            excel_path = self._find_excel(tmp_path)
            if excel_path is None:
                raise FileNotFoundError("Nenhuma planilha .xlsx encontrada no pacote do cliente.")

            stored_excel = import_dir / excel_path.name
            shutil.copy2(excel_path, stored_excel)

            image_files = self._find_images(tmp_path)
            stored_images: dict[Path, Path] = {}
            copied_images = 0
            image_engine = ImageEngine()
            for image in image_files:
                try:
                    destination = image_engine.store_standard_image(
                        image,
                        assets_dir,
                        f"{ImageEngine._filename_token(image.stem) or 'produto'}{ImageEngine.STANDARD_EXTENSION}",
                    )
                    stored_images[image] = destination
                    copied_images += 1
                except Exception:
                    continue

            image_index = {image.name.lower(): stored for image, stored in stored_images.items()}
            code_image_index = self._build_code_image_index(stored_images)

            products = ExcelImportService().import_products(stored_excel)
            products = [self._normalize_product(product, image_index, code_image_index) for product in products]

            missing_images = sum(1 for product in products if not product.image_path)
            review_products = sum(1 for product in products if "REVISAR" in product.searchable_text().upper())
            brands = sorted({product.brand for product in products if product.brand})

            return ClientPackageResult(
                products=products,
                excel_path=stored_excel,
                images_dir=assets_dir if image_files else None,
                copied_images=copied_images,
                missing_images=missing_images,
                review_products=review_products,
                brands=brands,
            )

    def _find_excel(self, root: Path) -> Path | None:
        candidates = sorted(root.rglob("*.xlsx"))
        if not candidates:
            return None
        for candidate in candidates:
            if "base" in candidate.name.lower() or "mestre" in candidate.name.lower():
                return candidate
        return candidates[0]

    def _find_images(self, root: Path) -> list[Path]:
        return [path for path in root.rglob("*") if path.is_file() and path.suffix.lower() in self.IMAGE_EXTENSIONS]

    def _normalize_product(self, product: Product, image_index: dict[str, Path], code_image_index: dict[str, Path]) -> Product:
        product.brand = self._normalize_brand(product.brand)
        product.automaker = self._normalize_automaker(product.automaker)
        product.vehicle = self._clean(product.vehicle)
        product.category = self._clean(product.category)
        product.description = self._clean(product.description)
        product.manufacturer_code = self._clean(product.manufacturer_code)

        raw_image = Path(product.image_path).name.lower() if product.image_path else ""
        if raw_image and raw_image in image_index:
            product.image_path = str(image_index[raw_image])
        else:
            product.image_path = self._guess_image_path(product.code, product.manufacturer_code, code_image_index)

        return product

    def _build_code_image_index(self, image_files: dict[Path, Path]) -> dict[str, Path]:
        index: dict[str, Path] = {}
        for image, stored in image_files.items():
            stem = image.stem.upper()
            compact = "".join(ch for ch in stem if ch.isalnum())
            if compact and any(ch.isdigit() for ch in compact):
                index.setdefault(compact.lower(), stored)
            for token in stem.replace("-", "_").replace(" ", "_").split("_"):
                normalized = "".join(ch for ch in token if ch.isalnum())
                if len(normalized) >= 4 and any(ch.isdigit() for ch in normalized):
                    index.setdefault(normalized.lower(), stored)
        return index

    def _guess_image_path(self, code: str, manufacturer_code: str, code_image_index: dict[str, Path]) -> str:
        candidates = []
        for raw in [code, manufacturer_code]:
            for part in str(raw or "").replace("/", " ").replace(";", " ").replace(",", " ").split():
                normalized = "".join(ch for ch in part if ch.isalnum()).lower()
                if len(normalized) >= 4:
                    candidates.append(normalized)
        for candidate in candidates:
            original = code_image_index.get(candidate)
            if original:
                return str(original)
        return ""

    def _normalize_brand(self, value: str) -> str:
        value = self._clean(value).upper()
        if value in {"TYC RETROVISORES", "TYC RETROVISOR", "TYC RETR", "TYC RETRO"}:
            return "TYC"
        return value

    def _normalize_automaker(self, value: str) -> str:
        value = self._clean(value).upper()
        corrections = {
            "CITROEN) OEN": "CITROËN",
            "CITROEN": "CITROËN",
            "LFHIOA)T": "FIAT",
            "GM": "GM / CHEVROLET",
            "CHEVROLET": "GM / CHEVROLET",
        }
        return corrections.get(value, value)

    @staticmethod
    def _clean(value: str) -> str:
        return " ".join(str(value or "").replace("\n", " ").replace("\r", " ").split()).strip()
