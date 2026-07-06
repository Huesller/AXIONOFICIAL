from __future__ import annotations

import json
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from PIL import Image, ImageOps

from axion.config.settings import SETTINGS
from axion.services.ai_visual.prompt_builder import AiVisualPromptBuilder


_SAFE_ID_RE = re.compile(r"[^a-zA-Z0-9_.-]+")


def vehicle_asset_key(automaker: str | None, vehicle: str | None) -> str:
    """Stable key consumed by Preview/PDF renderer.

    The renderer already resolves vehicle media using the format
    AUTOMAKER||VEHICLE. Keeping this helper centralized avoids the UI,
    Prompt Engine and Render Engine inventing their own key format.
    """

    automaker_token = str(automaker or "").strip().upper()
    vehicle_token = str(vehicle or "").strip().upper()
    return f"{automaker_token}||{vehicle_token}"


def brand_asset_key(brand: str | None) -> str:
    return str(brand or "").strip().upper()


def safe_asset_id(value: str | None, fallback: str = "asset") -> str:
    normalized = _SAFE_ID_RE.sub("_", str(value or "").strip().lower()).strip("._-")
    return normalized or fallback


@dataclass(slots=True)
class VehicleMediaAsset:
    automaker: str
    vehicle: str
    image_path: str = ""
    thumb_path: str = ""
    prompt: str = ""
    source: str = "manual"
    provider: str = ""
    created_at: str = ""
    updated_at: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return vehicle_asset_key(self.automaker, self.vehicle)

    def to_dict(self) -> dict[str, Any]:
        return {
            "automaker": self.automaker,
            "vehicle": self.vehicle,
            "image_path": self.image_path,
            "thumb_path": self.thumb_path,
            "prompt": self.prompt,
            "source": self.source,
            "provider": self.provider,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> "VehicleMediaAsset":
        payload = dict(data or {})
        return cls(
            automaker=str(payload.get("automaker") or "").strip(),
            vehicle=str(payload.get("vehicle") or "").strip(),
            image_path=str(payload.get("image_path") or "").strip(),
            thumb_path=str(payload.get("thumb_path") or "").strip(),
            prompt=str(payload.get("prompt") or "").strip(),
            source=str(payload.get("source") or "manual").strip() or "manual",
            provider=str(payload.get("provider") or "").strip(),
            created_at=str(payload.get("created_at") or "").strip(),
            updated_at=str(payload.get("updated_at") or "").strip(),
            metadata=dict(payload.get("metadata") or {}),
        )


@dataclass(slots=True)
class BrandMediaAsset:
    brand: str
    logo_path: str = ""
    thumb_path: str = ""
    prompt: str = ""
    source: str = "manual"
    provider: str = ""
    created_at: str = ""
    updated_at: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return brand_asset_key(self.brand)

    def to_dict(self) -> dict[str, Any]:
        return {
            "brand": self.brand,
            "logo_path": self.logo_path,
            "thumb_path": self.thumb_path,
            "prompt": self.prompt,
            "source": self.source,
            "provider": self.provider,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> "BrandMediaAsset":
        payload = dict(data or {})
        return cls(
            brand=str(payload.get("brand") or "").strip(),
            logo_path=str(payload.get("logo_path") or "").strip(),
            thumb_path=str(payload.get("thumb_path") or "").strip(),
            prompt=str(payload.get("prompt") or "").strip(),
            source=str(payload.get("source") or "manual").strip() or "manual",
            provider=str(payload.get("provider") or "").strip(),
            created_at=str(payload.get("created_at") or "").strip(),
            updated_at=str(payload.get("updated_at") or "").strip(),
            metadata=dict(payload.get("metadata") or {}),
        )


@dataclass(slots=True)
class MediaRuntimeSnapshot:
    vehicle_images: dict[str, str] = field(default_factory=dict)
    vehicle_thumbs: dict[str, str] = field(default_factory=dict)
    vehicle_prompts: dict[str, str] = field(default_factory=dict)
    brand_logos: dict[str, str] = field(default_factory=dict)
    brand_logo_prompts: dict[str, str] = field(default_factory=dict)

    def to_settings(self) -> dict[str, Any]:
        return {
            "vehicle_images": dict(self.vehicle_images),
            "vehicle_thumbs": dict(self.vehicle_thumbs),
            "vehicle_prompts": dict(self.vehicle_prompts),
            "brand_logos": dict(self.brand_logos),
            "brand_logo_prompts": dict(self.brand_logo_prompts),
            "vehicle_media_runtime_enabled": True,
        }


class VehicleMediaRepository:
    """Persistent repository for vehicle images, prompts and brand logo assets.

    B3.2.3 connects the Composer buttons to this repository:
    - Trocar: import_vehicle_image
    - Remover: remove_vehicle_image
    - Copiar Prompt: prompt_for_vehicle
    - Importar imagem validada externamente: import_vehicle_image
    - Aplicar: runtime_snapshot -> workspace.settings

    Data stays under DATA/assets, not inside the application package,
    so customer media survives application updates.
    """

    def __init__(self, root_dir: Path | None = None) -> None:
        self.root_dir = Path(root_dir or SETTINGS.vehicle_media_dir)
        self.vehicles_dir = self.root_dir / "vehicles"
        self.brands_dir = SETTINGS.brand_logos_dir
        self.thumbs_dir = self.root_dir / "thumbs"
        self.index_path = self.root_dir / "media_index.json"
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.vehicles_dir.mkdir(parents=True, exist_ok=True)
        self.brands_dir.mkdir(parents=True, exist_ok=True)
        self.thumbs_dir.mkdir(parents=True, exist_ok=True)

    def load_index(self) -> dict[str, Any]:
        if not self.index_path.exists():
            return {"vehicles": {}, "brands": {}}
        try:
            data = json.loads(self.index_path.read_text(encoding="utf-8"))
        except Exception:
            data = {}
        return {
            "vehicles": dict(data.get("vehicles") or {}),
            "brands": dict(data.get("brands") or {}),
        }

    def save_index(self, data: Mapping[str, Any]) -> None:
        payload = {
            "vehicles": dict(data.get("vehicles") or {}),
            "brands": dict(data.get("brands") or {}),
        }
        temp_path = self.index_path.with_suffix(".json.tmp")
        temp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")
        temp_path.replace(self.index_path)

    def get_vehicle(self, automaker: str, vehicle: str) -> VehicleMediaAsset:
        index = self.load_index()
        key = vehicle_asset_key(automaker, vehicle)
        raw = dict((index.get("vehicles") or {}).get(key) or {})
        if raw:
            return VehicleMediaAsset.from_dict(raw)
        return VehicleMediaAsset(
            automaker=str(automaker or "").strip(),
            vehicle=str(vehicle or "").strip(),
            prompt=AiVisualPromptBuilder.build_vehicle_prompt(automaker, vehicle),
        )

    def save_vehicle(self, asset: VehicleMediaAsset) -> VehicleMediaAsset:
        index = self.load_index()
        vehicles = dict(index.get("vehicles") or {})
        now = _now()
        if not asset.created_at:
            asset.created_at = now
        asset.updated_at = now
        vehicles[asset.key] = asset.to_dict()
        index["vehicles"] = vehicles
        self.save_index(index)
        return asset

    def set_vehicle_prompt(self, automaker: str, vehicle: str, prompt: str) -> VehicleMediaAsset:
        asset = self.get_vehicle(automaker, vehicle)
        asset.prompt = str(prompt or "").strip() or AiVisualPromptBuilder.build_vehicle_prompt(automaker, vehicle)
        return self.save_vehicle(asset)

    def import_vehicle_image(
        self,
        automaker: str,
        vehicle: str,
        source_path: Path,
        source: str = "manual",
        provider: str = "",
    ) -> VehicleMediaAsset:
        source_file = Path(source_path)
        if not source_file.is_file():
            raise FileNotFoundError(f"Imagem do veículo não encontrada: {source_file}")

        asset = self.get_vehicle(automaker, vehicle)
        stem = f"{safe_asset_id(automaker, 'marca')}_{safe_asset_id(vehicle, 'veiculo')}_{int(time.time() * 1000)}"
        destination = self.vehicles_dir / f"{stem}.jpg"
        thumb = self.thumbs_dir / f"{stem}_thumb.jpg"
        _save_catalog_image(source_file, destination, max_size=(1500, 950))
        _save_catalog_image(destination, thumb, max_size=(460, 300))
        asset.image_path = self._store_path(destination)
        asset.thumb_path = self._store_path(thumb)
        asset.source = source
        asset.provider = provider
        if not asset.prompt:
            asset.prompt = AiVisualPromptBuilder.build_vehicle_prompt(automaker, vehicle)
        return self.save_vehicle(asset)

    def remove_vehicle_image(self, automaker: str, vehicle: str, delete_files: bool = False) -> VehicleMediaAsset:
        asset = self.get_vehicle(automaker, vehicle)
        old_paths = [asset.image_path, asset.thumb_path]
        asset.image_path = ""
        asset.thumb_path = ""
        asset.source = "manual"
        asset.provider = ""
        saved = self.save_vehicle(asset)
        if delete_files:
            for raw_path in old_paths:
                try:
                    path = self._resolve_path(raw_path)
                    if path.exists() and self.root_dir in path.parents:
                        path.unlink()
                except Exception:
                    continue
        return saved

    def get_brand(self, brand: str) -> BrandMediaAsset:
        index = self.load_index()
        key = brand_asset_key(brand)
        raw = dict((index.get("brands") or {}).get(key) or {})
        if raw:
            return BrandMediaAsset.from_dict(raw)
        return BrandMediaAsset(
            brand=str(brand or "").strip(),
            prompt=AiVisualPromptBuilder.build_brand_logo_prompt(brand),
        )

    def save_brand(self, asset: BrandMediaAsset) -> BrandMediaAsset:
        index = self.load_index()
        brands = dict(index.get("brands") or {})
        now = _now()
        if not asset.created_at:
            asset.created_at = now
        asset.updated_at = now
        brands[asset.key] = asset.to_dict()
        index["brands"] = brands
        self.save_index(index)
        return asset

    def set_brand_prompt(self, brand: str, prompt: str) -> BrandMediaAsset:
        asset = self.get_brand(brand)
        asset.prompt = str(prompt or "").strip() or AiVisualPromptBuilder.build_brand_logo_prompt(brand)
        return self.save_brand(asset)

    def import_brand_logo(
        self,
        brand: str,
        source_path: Path,
        source: str = "manual",
        provider: str = "",
    ) -> BrandMediaAsset:
        source_file = Path(source_path)
        if not source_file.is_file():
            raise FileNotFoundError(f"Logo da marca não encontrado: {source_file}")

        asset = self.get_brand(brand)
        stem = f"{safe_asset_id(brand, 'marca')}_{int(time.time() * 1000)}"
        destination = self.brands_dir / f"{stem}.jpg"
        thumb = self.thumbs_dir / f"{stem}_logo_thumb.jpg"
        _save_catalog_image(source_file, destination, max_size=(900, 520))
        _save_catalog_image(destination, thumb, max_size=(360, 180))
        asset.logo_path = self._store_path(destination)
        asset.thumb_path = self._store_path(thumb)
        asset.source = source
        asset.provider = provider
        if not asset.prompt:
            asset.prompt = AiVisualPromptBuilder.build_brand_logo_prompt(brand)
        return self.save_brand(asset)

    def runtime_snapshot(self) -> MediaRuntimeSnapshot:
        index = self.load_index()
        snapshot = MediaRuntimeSnapshot()
        for key, raw in dict(index.get("vehicles") or {}).items():
            asset = VehicleMediaAsset.from_dict(raw)
            image_path = self._resolve_path(asset.image_path)
            thumb_path = self._resolve_path(asset.thumb_path)
            if asset.image_path and image_path.is_file():
                snapshot.vehicle_images[key] = str(image_path)
            if asset.thumb_path and thumb_path.is_file():
                snapshot.vehicle_thumbs[key] = str(thumb_path)
            if asset.prompt:
                snapshot.vehicle_prompts[key] = asset.prompt

        for key, raw in dict(index.get("brands") or {}).items():
            asset = BrandMediaAsset.from_dict(raw)
            logo_path = self._resolve_path(asset.logo_path)
            if asset.logo_path and logo_path.is_file():
                snapshot.brand_logos[key] = str(logo_path)
            if asset.prompt:
                snapshot.brand_logo_prompts[key] = asset.prompt
        return snapshot

    def _store_path(self, path: Path) -> str:
        try:
            return path.resolve().relative_to(SETTINGS.data_dir.resolve()).as_posix()
        except Exception:
            return str(path)

    def _resolve_path(self, raw_path: str | Path) -> Path:
        path = Path(str(raw_path or ""))
        if path.is_absolute():
            return path
        return SETTINGS.data_dir / path


class VehicleMediaService:
    """Use-case façade consumed by Composer UI buttons."""

    def __init__(self, repository: VehicleMediaRepository | None = None, ai_visual_service: Any | None = None) -> None:
        self.repository = repository or VehicleMediaRepository()
        self.ai_visual_service = ai_visual_service

    def prompt_for_vehicle(self, automaker: str, vehicle: str) -> str:
        asset = self.repository.get_vehicle(automaker, vehicle)
        if asset.prompt:
            return asset.prompt
        return AiVisualPromptBuilder.build_vehicle_prompt(automaker, vehicle)

    def set_vehicle_prompt(self, automaker: str, vehicle: str, prompt: str) -> VehicleMediaAsset:
        return self.repository.set_vehicle_prompt(automaker, vehicle, prompt)

    def import_vehicle_image(self, automaker: str, vehicle: str, source_path: Path) -> VehicleMediaAsset:
        return self.repository.import_vehicle_image(automaker, vehicle, source_path, source="manual")

    def remove_vehicle_image(self, automaker: str, vehicle: str) -> VehicleMediaAsset:
        return self.repository.remove_vehicle_image(automaker, vehicle)

    def generate_vehicle_image(self, automaker: str, vehicle: str, prompt: str | None = None, size: str = "1024x1024") -> VehicleMediaAsset:
        selected_prompt = str(prompt or "").strip() or self.prompt_for_vehicle(automaker, vehicle)
        self.repository.set_vehicle_prompt(automaker, vehicle, selected_prompt)
        if self.ai_visual_service is None:
            raise RuntimeError(
                "Nenhum provedor de IA configurado para gerar imagem do veículo. "
                "Use 'Copiar Prompt' ou configure AiVisualService."
            )
        if hasattr(self.ai_visual_service, "generate_for_vehicle"):
            result = self.ai_visual_service.generate_for_vehicle(
                automaker=automaker,
                vehicle=vehicle,
                prompt=selected_prompt,
                output_dir=self.repository.vehicles_dir,
                size=size,
            )
            output_path = Path(getattr(result, "output_path", result))
        else:
            raise RuntimeError("AiVisualService não suporta generate_for_vehicle.")
        return self.repository.import_vehicle_image(
            automaker,
            vehicle,
            output_path,
            source="ai",
            provider=str(getattr(result, "provider", "ai")),
        )

    def prompt_for_brand_logo(self, brand: str) -> str:
        asset = self.repository.get_brand(brand)
        if asset.prompt:
            return asset.prompt
        return AiVisualPromptBuilder.build_brand_logo_prompt(brand)

    def set_brand_prompt(self, brand: str, prompt: str) -> BrandMediaAsset:
        return self.repository.set_brand_prompt(brand, prompt)

    def import_brand_logo(self, brand: str, source_path: Path) -> BrandMediaAsset:
        return self.repository.import_brand_logo(brand, source_path, source="manual")

    def runtime_settings(self) -> dict[str, Any]:
        return self.repository.runtime_snapshot().to_settings()

    def apply_to_workspace(self, workspace: Any) -> dict[str, Any]:
        settings = self.runtime_settings()
        if hasattr(workspace, "settings") and isinstance(workspace.settings, dict):
            workspace.settings.update(settings)
        return settings


def _now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _save_catalog_image(source: Path, destination: Path, max_size: tuple[int, int]) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as image:
        image = ImageOps.exif_transpose(image)
        if image.mode in {"RGBA", "LA"} or (image.mode == "P" and "transparency" in image.info):
            rgba = image.convert("RGBA")
            canvas = Image.new("RGB", rgba.size, "white")
            canvas.paste(rgba, mask=rgba.split()[-1])
            output = canvas
        else:
            output = image.convert("RGB")
        output = ImageOps.contain(output, max_size, Image.Resampling.LANCZOS)
        output.save(destination, "JPEG", quality=92, optimize=True)
    return destination
