from __future__ import annotations

import csv
import re
import shutil
import time
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageOps

from axion.config.settings import SETTINGS


@dataclass(slots=True)
class ImageImportResult:
    scanned: int = 0
    copied: int = 0
    matched: int = 0
    thumbnails: int = 0
    target_dir: Path | None = None


class ImageEngine:
    """Image import service for the V10 data foundation.

    Strategy:
    - do not copy entire image libraries into a project;
    - do not convert source images in bulk;
    - do not calculate heavy hashes in bulk;
    - create lightweight thumbnails only for linked products;
    - keep source and preview paths explicit on the card.
    """

    EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".jfif", ".bmp"}
    STANDARD_EXTENSION = ".jpg"

    def import_for_card(self, source_path: Path, project_dir: Path, card: dict) -> Path:
        """Importa uma imagem validada e salva como Asset Oficial.

        V10 keeps reusable product media in the data directory and stores
        thumbnails under assets/product_thumbs for preview.
        """
        source = Path(source_path)
        if not source.is_file() or source.suffix.lower() not in self.EXTENSIONS:
            raise ValueError("Selecione uma imagem JPG, JPEG, PNG, WEBP, JFIF ou BMP.")

        manufacturer_key = self._manufacturer_asset_key(card)
        internal_key = self._internal_asset_key(card)
        if not manufacturer_key and not internal_key:
            fallback = self._product_code_from_path(source) or self._filename_token(source.stem)
            internal_key = fallback or "produto"

        source_for_card = self.save_official_asset_for_card(
            source=source,
            project_dir=project_dir,
            card=card,
            save_mode="both",
        )

        thumbs_dir = self.thumbs_dir(project_dir)
        thumbs_dir.mkdir(parents=True, exist_ok=True)
        thumb_key = manufacturer_key or internal_key or self._filename_token(source_for_card.stem) or "produto"

        # Keep replacement thumbnails versioned so preview caches cannot reuse
        # stale pixels after a manual image change.
        thumb_version = str(int(time.time() * 1000))
        thumb = self._thumbnail_path(thumbs_dir, f"{thumb_key}_{thumb_version}_thumb", source_for_card)
        self._ensure_thumbnail(source_for_card, thumb)
        card["image_updated_at"] = thumb_version

        card["source_image_path"] = str(source_for_card)
        card["original_image_path"] = str(source_for_card)
        card["print_image_path"] = str(source_for_card)
        card["thumb_path"] = str(thumb)
        card["image_path"] = str(thumb)
        card["image_source"] = "official_asset"
        if manufacturer_key:
            card["asset_key"] = manufacturer_key
            card["asset_key_type"] = "manufacturer_code"
        elif internal_key:
            card["asset_key"] = internal_key
            card["asset_key_type"] = "internal_code"
        return source_for_card

    def import_and_link(self, source_dir: Path, project_dir: Path, pages: list[dict]) -> ImageImportResult:
        """Index and link images without duplicating the source library.

        Processing rule:
        - do not copy the entire image base into the project;
        - do not convert images during bulk import;
        - do not calculate full file hashes;
        - link cards directly to the original image path;
        - create only small preview thumbnails for matched cards.
        """
        source_dir = Path(source_dir)
        thumbs_dir = self.thumbs_dir(project_dir)
        thumbs_dir.mkdir(parents=True, exist_ok=True)

        image_files = [
            path
            for path in source_dir.rglob("*")
            if path.is_file() and path.suffix.lower() in self.EXTENSIONS
        ]
        csv_index = self._load_matched_csv_index(source_dir, project_dir)
        index: dict[str, Path] = {}

        for source in image_files:
            product_code = (
                self._product_code_from_path(source)
                or self._product_code_from_matched_csv(source, csv_index)
            )
            if product_code:
                index.setdefault(product_code, source)
            for token in self.tokens_for_source_path(source):
                index.setdefault(token, source)

        matched = 0
        thumbnails = 0
        linked_paths: set[Path] = set()

        for card in self._cards(pages):
            match = self.find_image_for_card(card, index)
            if not match:
                continue

            card["image_path"] = str(match)
            thumb = self._thumbnail_path(thumbs_dir, self._thumbnail_identity_for_card(card, match), match)
            card["thumb_path"] = str(thumb)
            card["image_source"] = "indexed"
            matched += 1

            if match not in linked_paths:
                linked_paths.add(match)
                if self._ensure_thumbnail(match, thumb):
                    thumbnails += 1
            elif not thumb.exists() and self._ensure_thumbnail(match, thumb):
                thumbnails += 1

        return ImageImportResult(
            scanned=len(image_files),
            copied=0,
            matched=matched,
            thumbnails=thumbnails,
            target_dir=source_dir,
        )

    def rebuild_links(self, project_dir: Path, pages: list[dict]) -> ImageImportResult:
        matched = 0
        thumbnails = 0
        thumbs_dir = self.thumbs_dir(project_dir)
        for card in self._cards(pages):
            source = Path(str(card.get("source_image_path") or card.get("original_image_path") or card.get("print_image_path") or ""))
            if not source.exists():
                continue
            code = self._best_card_code(card) or self._product_code_from_path(source) or source.stem
            thumb = self._thumbnail_path(thumbs_dir, f"{self._filename_token(code)}_thumb", source)
            if self._ensure_thumbnail(source, thumb):
                thumbnails += 1
            card["thumb_path"] = str(thumb)
            card["image_path"] = str(thumb)
            matched += 1
        return ImageImportResult(scanned=matched, copied=0, matched=matched, thumbnails=thumbnails, target_dir=thumbs_dir)

    @classmethod
    def asset_library_root(cls, project_dir: Path) -> Path:
        """Return the global V10 assets root outside the application package."""
        return SETTINGS.asset_library_dir

    @classmethod
    def products_dir(cls, project_dir: Path) -> Path:
        return cls.asset_library_root(project_dir) / "products"

    @classmethod
    def thumbs_dir(cls, project_dir: Path) -> Path:
        return SETTINGS.product_thumbs_dir

    @classmethod
    def ai_visuals_dir(cls, project_dir: Path) -> Path:
        return cls.asset_library_root(project_dir) / "ai_visuals"
    @classmethod
    def official_by_manufacturer_dir(cls, project_dir: Path) -> Path:
        return cls.asset_library_root(project_dir) / "official_by_manufacturer"

    @classmethod
    def official_by_internal_dir(cls, project_dir: Path) -> Path:
        return cls.asset_library_root(project_dir) / "official_by_internal"

    @classmethod
    def history_dir(cls, project_dir: Path) -> Path:
        return cls.asset_library_root(project_dir) / "history"

    @classmethod
    def exports_dir(cls, project_dir: Path) -> Path:
        return cls.asset_library_root(project_dir) / "exports"

    @classmethod
    def official_asset_path_for_card(cls, project_dir: Path, card: dict, prefer: str = "manufacturer") -> Path | None:
        manufacturer_key = cls._manufacturer_asset_key(card)
        internal_key = cls._internal_asset_key(card)
        candidates: list[Path] = []
        if prefer == "manufacturer":
            if manufacturer_key:
                candidates.extend(cls._asset_candidates(cls.official_by_manufacturer_dir(project_dir), manufacturer_key))
            if internal_key:
                candidates.extend(cls._asset_candidates(cls.official_by_internal_dir(project_dir), internal_key))
        else:
            if internal_key:
                candidates.extend(cls._asset_candidates(cls.official_by_internal_dir(project_dir), internal_key))
            if manufacturer_key:
                candidates.extend(cls._asset_candidates(cls.official_by_manufacturer_dir(project_dir), manufacturer_key))
        for candidate in candidates:
            if candidate.exists() and candidate.is_file():
                return candidate
        return None

    @classmethod
    def save_official_asset_for_card(cls, source: Path, project_dir: Path, card: dict, save_mode: str = "both") -> Path:
        """Copia a imagem para a biblioteca oficial usando fabricante e/ou interno.

        save_mode:
        - manufacturer: salva apenas por código fabricante;
        - internal: salva apenas por código interno;
        - both: salva nos dois quando disponíveis.
        """
        source = Path(source)
        if not source.exists() or not source.is_file():
            raise ValueError("Imagem de origem não encontrada.")

        manufacturer_key = cls._manufacturer_asset_key(card)
        internal_key = cls._internal_asset_key(card)
        extension = cls._preferred_asset_extension(source)

        targets: list[Path] = []
        if save_mode in {"manufacturer", "both"} and manufacturer_key:
            targets.append(cls.official_by_manufacturer_dir(project_dir) / f"{manufacturer_key}{extension}")
        if save_mode in {"internal", "both"} and internal_key:
            targets.append(cls.official_by_internal_dir(project_dir) / f"{internal_key}{extension}")
        if not targets:
            fallback_key = cls._filename_token(source.stem) or "produto"
            targets.append(cls.official_by_internal_dir(project_dir) / f"{fallback_key}{extension}")

        primary = targets[0]
        for target in targets:
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                cls._archive_existing_asset(target, project_dir)
            if source.resolve() != target.resolve():
                shutil.copy2(source, target)
            # Força atualização do mtime mesmo quando a imagem baixada veio com data antiga.
            # Sem isso o thumbnail antigo pode parecer "mais novo" e não ser recriado.
            try:
                now = time.time()
                os.utime(target, (now, now))
            except Exception:
                pass

        return primary

    @classmethod
    def migrate_cards_to_asset_library(cls, cards: list[dict], project_dir: Path, save_mode: str = "both") -> dict:
        """Migra imagens já vinculadas nos cards para a Asset Library oficial."""
        result = {
            "processed": 0,
            "saved_manufacturer": 0,
            "saved_internal": 0,
            "skipped_no_image": 0,
            "skipped_no_code": 0,
            "errors": 0,
        }
        for card in cards:
            source = cls._first_existing_card_image(card)
            if not source:
                result["skipped_no_image"] += 1
                continue

            manufacturer_key = cls._manufacturer_asset_key(card)
            internal_key = cls._internal_asset_key(card)
            if not manufacturer_key and not internal_key:
                result["skipped_no_code"] += 1
                continue

            try:
                official = cls.save_official_asset_for_card(source, project_dir, card, save_mode=save_mode)
                thumb_key = manufacturer_key or internal_key or cls._filename_token(official.stem)
                thumb = cls._thumbnail_path(cls.thumbs_dir(project_dir), f"{thumb_key}_thumb", official)
                cls._ensure_thumbnail(official, thumb)

                card["source_image_path"] = str(official)
                card["original_image_path"] = str(official)
                card["print_image_path"] = str(official)
                card["thumb_path"] = str(thumb)
                card["image_path"] = str(thumb)
                card["image_source"] = "official_asset"
                if manufacturer_key:
                    card["asset_key"] = manufacturer_key
                    card["asset_key_type"] = "manufacturer_code"
                elif internal_key:
                    card["asset_key"] = internal_key
                    card["asset_key_type"] = "internal_code"

                result["processed"] += 1
                if save_mode in {"manufacturer", "both"} and manufacturer_key:
                    result["saved_manufacturer"] += 1
                if save_mode in {"internal", "both"} and internal_key:
                    result["saved_internal"] += 1
            except Exception:
                result["errors"] += 1
        return result

    @classmethod
    def export_cards_images(cls, cards: list[dict], project_dir: Path, naming: str = "manufacturer") -> Path:
        """Exporta imagens vinculadas com nome por fabricante ou código interno.

        Legacy callers that still send "both" fall back to "manufacturer".
        """
        safe_naming = naming if naming in {"manufacturer", "internal"} else "manufacturer"
        export_root = cls.exports_dir(project_dir) / f"images_by_{safe_naming}"
        if export_root.exists():
            shutil.rmtree(export_root)
        export_root.mkdir(parents=True, exist_ok=True)

        for card in cards:
            source = cls._first_existing_card_image(card)
            if not source:
                continue
            keys: list[str] = []
            manufacturer_key = cls._manufacturer_asset_key(card)
            internal_key = cls._internal_asset_key(card)
            if safe_naming == "manufacturer" and manufacturer_key:
                keys.append(manufacturer_key)
            if safe_naming == "internal" and internal_key:
                keys.append(internal_key)
            if not keys:
                continue
            ext = cls._preferred_asset_extension(source)
            for key in keys:
                target = export_root / f"{key}{ext}"
                shutil.copy2(source, target)
        return export_root

    @classmethod
    def _first_existing_card_image(cls, card: dict) -> Path | None:
        for key in ("source_image_path", "original_image_path", "print_image_path", "image_path", "thumb_path"):
            raw = str(card.get(key) or "").strip()
            if not raw:
                continue
            path = Path(raw)
            if path.exists() and path.is_file():
                return path
        return None

    @classmethod
    def _manufacturer_asset_key(cls, card: dict) -> str:
        for key in ("manufacturer_code", "codigo_fabricante", "fabricante_codigo", "factory_code", "oem", "ean"):
            token = cls._asset_key(card.get(key))
            if token:
                return token
        return ""

    @classmethod
    def _internal_asset_key(cls, card: dict) -> str:
        for key in ("code", "internal_code", "internal_reference", "codigo", "codigo_interno", "reference"):
            token = cls._asset_key(card.get(key))
            if token:
                return token
        return ""

    @staticmethod
    def _asset_key(value: object) -> str:
        token = re.sub(r"[^A-Z0-9]+", "", str(value or "").upper())
        return token[:90]

    @staticmethod
    def _preferred_asset_extension(source: Path) -> str:
        if ImageEngine._image_has_alpha(Path(source)):
            return ".png"
        suffix = Path(source).suffix.lower()
        if suffix in {".jpg", ".jpeg", ".png", ".webp"}:
            return ".jpg" if suffix == ".jpeg" else suffix
        return ".jpg"

    @classmethod
    def _asset_candidates(cls, root: Path, key: str) -> list[Path]:
        clean = cls._asset_key(key)
        return [root / f"{clean}{ext}" for ext in (".jpg", ".jpeg", ".png", ".webp", ".jfif", ".bmp")]

    @classmethod
    def _archive_existing_asset(cls, target: Path, project_dir: Path) -> None:
        try:
            if not target.exists():
                return
            import time
            import os
            stamp = time.strftime("%Y%m%d_%H%M%S")
            archive = cls.history_dir(project_dir) / f"{target.stem}_{stamp}{target.suffix}"
            archive.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, archive)
        except Exception:
            pass


    @classmethod
    def tokens_for_path(cls, path: Path) -> set[str]:
        raw = path.stem.upper()
        tokens = set(re.findall(r"[A-Z0-9]{3,}", raw))
        tokens.update(re.findall(r"\d{5,}", raw))
        compact = re.sub(r"[^A-Z0-9]", "", raw)
        if compact:
            tokens.add(compact)
        return tokens

    @classmethod
    def tokens_for_source_path(cls, path: Path) -> set[str]:
        values: set[str] = set()
        candidates = [path.stem]
        candidates.extend(parent.name for parent in path.parents[:4])
        for candidate in candidates:
            raw = str(candidate or "").upper()
            values.update(re.findall(r"[A-Z0-9]{3,}", raw))
            values.update(re.findall(r"\d{5,}", raw))
            compact = re.sub(r"[^A-Z0-9]", "", raw)
            if compact:
                values.add(compact)
        return values

    @classmethod
    def _thumbnail_identity_for_card(cls, card: dict, source: Path) -> str:
        for key in (
            "code",
            "manufacturer_code",
            "internal_code",
            "reference",
            "internal_reference",
            "codigo",
            "codigo_interno",
            "codigo_fabricante",
        ):
            token = cls._filename_token(card.get(key))
            if token:
                return token[:80]
        return cls._filename_token(source.stem) or "produto"

    @classmethod
    def find_image_for_card(cls, card: dict, index: dict[str, Path]) -> Path | None:
        for key in (
            "code", "manufacturer_code", "internal_code", "reference", "internal_reference",
            "codigo", "codigo_interno", "codigo_fabricante"
        ):
            raw = str(card.get(key) or "").upper().strip()
            if not raw:
                continue
            parts = re.split(r"[/,;\s\-_]+", raw)
            for part in parts:
                token = re.sub(r"[^A-Z0-9]", "", part)
                if len(token) >= 3 and token in index:
                    return index[token]
        for value in card.values():
            if isinstance(value, str):
                for token in re.findall(r"\d{5,}", value):
                    if token in index:
                        return index[token]
        return None

    @classmethod
    def _build_fast_source_index(cls, image_files: list[Path], csv_index: dict[str, str]) -> dict[str, Path]:
        index: dict[str, Path] = {}
        for source in image_files:
            code = cls._product_code_from_path(source) or cls._product_code_from_matched_csv(source, csv_index)
            if code:
                index.setdefault(code, source)
            for token in cls.tokens_for_path(source):
                index.setdefault(token, source)
            parent_code = cls._numeric_token(source.parent.name)
            if parent_code:
                index.setdefault(parent_code, source)
        return index

    @classmethod
    def _product_code_from_path(cls, path: Path) -> str:
        candidates = [path.stem]
        candidates.extend(parent.name for parent in path.parents[:5])
        for candidate in candidates:
            text = str(candidate).upper()
            # Prefer 5-7 digit product references. Avoid choosing huge hashes or dates when possible.
            numbers = re.findall(r"\d{5,7}", text)
            if numbers:
                return numbers[0]
            any_numbers = re.findall(r"\d{5,}", text)
            if any_numbers:
                return any_numbers[0]
        return ""

    @staticmethod
    def _numeric_token(value: object) -> str:
        numbers = re.findall(r"\d{5,7}", str(value or ""))
        return numbers[0] if numbers else ""

    @classmethod
    def _best_card_code(cls, card: dict) -> str:
        for key in ("code", "internal_code", "internal_reference", "codigo", "codigo_interno", "reference", "manufacturer_code", "codigo_fabricante"):
            raw = str(card.get(key) or "").strip()
            numbers = re.findall(r"\d{5,7}", raw)
            if numbers:
                return numbers[0]
            token = re.sub(r"[^A-Z0-9]", "", raw.upper())
            if len(token) >= 3:
                return token
        return ""

    @classmethod
    def _load_matched_csv_index(cls, source_dir: Path, project_dir: Path) -> dict[str, str]:
        search_roots = [
            Path(source_dir),
            Path(source_dir).parent,
            Path(project_dir),
            Path(project_dir).parent,
            Path(project_dir).parent.parent if Path(project_dir).parent else Path(project_dir),
            Path.cwd(),
            Path.cwd().parent,
        ]

        csv_files: list[Path] = []
        seen: set[Path] = set()
        for root in search_roots:
            try:
                root = root.resolve()
            except Exception:
                continue
            candidate = root / "matched.csv"
            if candidate.exists() and candidate not in seen:
                csv_files.append(candidate)
                seen.add(candidate)

        index: dict[str, str] = {}
        for csv_path in csv_files:
            try:
                with csv_path.open("r", encoding="utf-8-sig", newline="", errors="ignore") as handle:
                    reader = csv.DictReader(handle)
                    for row in reader:
                        code = re.sub(r"[^0-9A-Z]", "", str(row.get("codigo") or row.get("code") or "").upper())
                        if not code:
                            continue
                        for key in ("origem", "destino", "source", "path", "arquivo", "file", "imagem", "image"):
                            raw_path = str(row.get(key) or "").strip()
                            if not raw_path:
                                continue
                            for value in (raw_path, Path(raw_path).name, Path(raw_path).stem):
                                normalized = cls._normalize_match_path(value)
                                if normalized:
                                    index.setdefault(normalized, code)
            except Exception:
                continue
        return index

    @classmethod
    def _product_code_from_matched_csv(cls, path: Path, csv_index: dict[str, str]) -> str:
        if not csv_index:
            return ""
        keys = [
            cls._normalize_match_path(str(path)),
            cls._normalize_match_path(path.name),
            cls._normalize_match_path(path.stem),
        ]
        try:
            keys.append(cls._normalize_match_path(str(path.resolve())))
        except Exception:
            pass
        for key in keys:
            if key and key in csv_index:
                return csv_index[key]
        return ""

    @staticmethod
    def _normalize_match_path(value: str) -> str:
        return re.sub(r"[^A-Z0-9]+", "", str(value or "").upper())

    @staticmethod
    def _filename_token(value: object) -> str:
        return re.sub(r"[^A-Z0-9]+", "_", str(value or "").upper()).strip("_")[:70]

    @staticmethod
    def _cards(pages: list[dict]) -> Iterable[dict]:
        for page in pages:
            for card in page.get("cards", []):
                yield card

    @classmethod
    def store_standard_image(cls, source: Path, target_dir: Path, preferred_name: str) -> Path:
        destination = target_dir / preferred_name
        preserve_alpha = cls._image_has_alpha(source)
        if preserve_alpha:
            destination = destination.with_suffix(".png")
        target_dir.mkdir(parents=True, exist_ok=True)
        with Image.open(source) as image:
            image = ImageOps.exif_transpose(image)
            if preserve_alpha:
                output = image.convert("RGBA")
                output.save(destination, "PNG", optimize=True)
            else:
                output = image.convert("RGB")
                output.save(destination, "JPEG", quality=92, optimize=True)
        return destination

    @staticmethod
    def _image_has_alpha(source: Path) -> bool:
        try:
            with Image.open(source) as image:
                return image.mode in {"RGBA", "LA"} or (image.mode == "P" and "transparency" in image.info)
        except Exception:
            return False

    @classmethod
    def _thumbnail_path(cls, thumbs_dir: Path, stem: str, source: Path) -> Path:
        suffix = ".png" if cls._image_has_alpha(source) else ".jpg"
        return Path(thumbs_dir) / f"{stem}{suffix}"

    @staticmethod
    def _ensure_thumbnail(source: Path, thumb: Path) -> bool:
        try:
            source = Path(source)
            thumb = Path(thumb)
            preserve_alpha = ImageEngine._image_has_alpha(source)
            thumb = thumb.with_suffix(".png" if preserve_alpha else ".jpg")
            if thumb.exists() and thumb.stat().st_mtime >= source.stat().st_mtime:
                return False
            thumb.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(source) as image:
                image = ImageOps.exif_transpose(image)
                if preserve_alpha:
                    image = ImageOps.contain(image.convert("RGBA"), (360, 240), Image.Resampling.LANCZOS)
                    canvas = Image.new("RGBA", (360, 240), (255, 255, 255, 0))
                    canvas.alpha_composite(image, ((360 - image.width) // 2, (240 - image.height) // 2))
                    canvas.save(thumb, "PNG", optimize=True)
                else:
                    image = ImageOps.contain(image.convert("RGB"), (360, 240), Image.Resampling.LANCZOS)
                    canvas = Image.new("RGB", (360, 240), "white")
                    canvas.paste(image, ((360 - image.width) // 2, (240 - image.height) // 2))
                    canvas.save(thumb, "JPEG", quality=82, optimize=True)
            return True
        except Exception:
            return False

    def _build_library_index(self, project_dir: Path) -> dict[str, Path]:
        # Compatibilidade com builds anteriores.
        index: dict[str, Path] = {}
        for root in (self.products_dir(project_dir), self.thumbs_dir(project_dir)):
            if not root.exists():
                continue
            for path in root.rglob("*"):
                if path.is_file() and path.suffix.lower() in self.EXTENSIONS:
                    for token in self.tokens_for_path(path):
                        index.setdefault(token, path)
        return index
