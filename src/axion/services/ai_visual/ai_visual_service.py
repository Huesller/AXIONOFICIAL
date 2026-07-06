from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

from axion.engines.asset_engine import ImageEngine
from axion.services.ai_visual.prompt_builder import AiVisualPromptBuilder
from axion.services.ai_visual.product_analyzer import ProductAnalysis, ProductAnalyzer


@dataclass(slots=True)
class AiVisualResult:
    output_path: Path
    prompt: str
    provider: str
    status: str = "ok"


class AiVisualService:
    """AXION Visual IA.

    FIX5:
    - lê OPENAI_API_KEY do ambiente ou de .env próximo do projeto;
    - salva imagem IA original em asset_library/ai_visuals;
    - gera thumbnail leve para preview;
    - mantém caminho original para impressão/exportação.
    """

    DEFAULT_MODEL = "gpt-image-1"

    def __init__(self, image_engine: ImageEngine | None = None) -> None:
        self.image_engine = image_engine or ImageEngine()

    def generate_for_card(
        self,
        card: dict,
        project_dir: Path,
        reference_image: Path | None = None,
        size: str = "1024x1024",
        mode: str = AiVisualPromptBuilder.MODE_SHOWCASE,
    ) -> AiVisualResult:
        self._load_env_near(project_dir)
        reference = reference_image or self._card_reference_image(card)
        use_reference = bool(reference and Path(reference).exists())
        prompt = AiVisualPromptBuilder.build(card, use_existing_image=use_reference, mode=mode)

        output_dir = self.image_engine.ai_visuals_dir(project_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        code = ImageEngine._filename_token(card.get("code")) or "PRODUTO"
        stamp = time.strftime("%Y%m%d_%H%M%S")
        output_path = output_dir / f"{code}_AI_{stamp}.png"

        image_bytes = self._call_openai_image_api(prompt=prompt, size=size)
        self._save_catalog_ready_image(image_bytes, output_path)

        thumb = self.image_engine.thumbs_dir(project_dir) / f"{output_path.stem}_thumb.jpg"
        self.image_engine._ensure_thumbnail(output_path, thumb)

        card["source_image_path"] = str(output_path)
        card["original_image_path"] = str(output_path)
        card["print_image_path"] = str(output_path)
        card["thumb_path"] = str(thumb)
        card["image_path"] = str(thumb)
        card["ai_visual_prompt"] = prompt
        card["ai_visual_provider"] = "openai"
        card["ai_visual_created_at"] = time.strftime("%Y-%m-%d %H:%M:%S")

        return AiVisualResult(output_path=output_path, prompt=prompt, provider="openai")

    def analyze_card(self, card: dict, has_image: bool | None = None) -> ProductAnalysis:
        return ProductAnalyzer.analyze(card, has_image=has_image)

    def build_prompt_for_card(
        self,
        card: dict,
        use_existing_image: bool = False,
        mode: str = AiVisualPromptBuilder.MODE_SHOWCASE,
        target_side: str | None = None,
    ) -> str:
        analysis = self.analyze_card(card, has_image=use_existing_image)
        return AiVisualPromptBuilder.build(
            card,
            use_existing_image=use_existing_image,
            mode=mode,
            target_side=target_side,
            analysis=analysis,
        )


    def build_prompt_for_vehicle(self, automaker: str, vehicle: str, year_group: str | None = None) -> str:
        return AiVisualPromptBuilder.build_vehicle_prompt(automaker, vehicle, year_group=year_group)

    def generate_for_vehicle(
        self,
        automaker: str,
        vehicle: str,
        prompt: str | None,
        output_dir: Path,
        size: str = "1024x1024",
    ) -> AiVisualResult:
        self._load_env_near(Path(output_dir))
        selected_prompt = str(prompt or "").strip() or self.build_prompt_for_vehicle(automaker, vehicle)
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        safe_brand = ImageEngine._filename_token(automaker) or "MARCA"
        safe_vehicle = ImageEngine._filename_token(vehicle) or "VEICULO"
        stamp = time.strftime("%Y%m%d_%H%M%S")
        output_path = output_dir / f"{safe_brand}_{safe_vehicle}_AI_{stamp}.jpg"
        image_bytes = self._call_openai_image_api(prompt=selected_prompt, size=size)
        self._save_catalog_ready_image(image_bytes, output_path)
        return AiVisualResult(output_path=output_path, prompt=selected_prompt, provider="openai")

    @staticmethod
    def _card_reference_image(card: dict) -> Path | None:
        for key in ("source_image_path", "original_image_path", "print_image_path", "image_path"):
            value = str(card.get(key) or "").strip()
            if value and Path(value).exists():
                return Path(value)
        return None

    @staticmethod
    def _load_env_near(project_dir: Path) -> None:
        roots = []
        project_dir = Path(project_dir)
        roots.extend([project_dir, project_dir.parent, project_dir.parent.parent if project_dir.parent else project_dir, Path.cwd(), Path.cwd().parent])
        for root in roots:
            env_path = root / ".env"
            if not env_path.exists():
                continue
            try:
                for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, value = line.split("=", 1)
                    key = key.strip()
                    value = value.strip().strip('"').strip("'")
                    if key and key not in os.environ:
                        os.environ[key] = value
            except Exception:
                continue

    def _call_openai_image_api(self, prompt: str, size: str) -> bytes:
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError(
                "OPENAI_API_KEY não configurada. Crie um arquivo .env na pasta da AXION com:\n\nOPENAI_API_KEY=sua_chave_aqui"
            )

        payload = {
            "model": os.getenv("AXION_IMAGE_MODEL", self.DEFAULT_MODEL),
            "prompt": prompt,
            "size": size,
            "n": 1,
        }
        request = urllib.request.Request(
            "https://api.openai.com/v1/images/generations",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"Falha OpenAI Images API: HTTP {exc.code} - {detail[:500]}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Falha de conexão com OpenAI Images API: {exc}") from exc

        item = (data.get("data") or [{}])[0]
        b64 = item.get("b64_json")
        if b64:
            return base64.b64decode(b64)

        url = item.get("url")
        if url:
            with urllib.request.urlopen(url, timeout=180) as response:
                return response.read()

        raise RuntimeError("Resposta da API não trouxe imagem em b64_json nem URL.")

    @staticmethod
    def _save_catalog_ready_image(image_bytes: bytes, output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = output_path.with_suffix(".raw")
        temp_path.write_bytes(image_bytes)
        try:
            with Image.open(temp_path) as image:
                image = ImageOps.exif_transpose(image)
                has_alpha = image.mode in {"RGBA", "LA"} or (image.mode == "P" and "transparency" in image.info)
                if output_path.suffix.lower() == ".png" and has_alpha:
                    image = ImageOps.contain(image.convert("RGBA"), (1600, 1600), Image.Resampling.LANCZOS)
                    canvas = Image.new("RGBA", (1600, 1600), (255, 255, 255, 0))
                    canvas.alpha_composite(image, ((1600 - image.width) // 2, (1600 - image.height) // 2))
                    canvas.save(output_path, "PNG", optimize=True)
                    return
                image = ImageOps.contain(image.convert("RGB"), (1600, 1600), Image.Resampling.LANCZOS)
                canvas = Image.new("RGB", (1600, 1600), "white")
                canvas.paste(image, ((1600 - image.width) // 2, (1600 - image.height) // 2))
                if output_path.suffix.lower() == ".png":
                    canvas.save(output_path, "PNG", optimize=True)
                else:
                    canvas.save(output_path, "JPEG", quality=94, optimize=True)
        finally:
            try:
                temp_path.unlink()
            except OSError:
                pass
