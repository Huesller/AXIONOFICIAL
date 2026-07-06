from __future__ import annotations

from PIL import Image

from axion.engines.asset_engine import ImageEngine
from axion.services.ai_visual.ai_visual_service import AiVisualService
from axion.services.ai_visual.prompt_builder import AiVisualPromptBuilder
from axion.services.ai_visual.product_analyzer import ProductAnalyzer


def test_central_grille_does_not_gain_side_from_category():
    analysis = ProductAnalyzer.analyze(
        {
            "description": "GRADE CENTRAL INFERIOR PARACHOQUE AUDI A4 1994 A 1998",
            "category": "GRADE",
            "automaker": "AUDI",
            "vehicle": "A4",
        },
        has_image=False,
    )

    assert analysis.has_side is False
    assert analysis.side == ""
    assert analysis.supports_pair is False
    assert analysis.supports_opposite is False


def test_lateral_grille_right_supports_pair_and_opposite():
    analysis = ProductAnalyzer.analyze(
        {
            "description": "GRADE LATERAL INFERIOR PARACHOQUE AUDI A4 1994 A 1998 DIREITA",
            "category": "GRADE",
        },
        has_image=True,
    )

    assert analysis.has_reference is True
    assert analysis.has_side is True
    assert analysis.side == "direita"
    assert analysis.opposite_side == "esquerda"
    assert analysis.supports_pair is True
    assert analysis.supports_opposite is True


def test_farol_direito_and_capo_side_rules():
    farol = ProductAnalyzer.analyze(
        {"description": "FAROL AUDI A3 2001 A 2003 DIREITO CROMADO", "category": "FAROL"},
        has_image=False,
    )
    capo = ProductAnalyzer.analyze({"description": "CAPO AUDI A4", "category": "CAPO"}, has_image=False)

    assert farol.side == "direita"
    assert farol.opposite_side == "esquerda"
    assert capo.has_side is False
    assert capo.supports_pair is False


def test_prompt_modes_express_requested_visual_intent():
    card = {
        "description": "FAROL AUDI A3 2001 A 2003 DIREITO CROMADO",
        "category": "FAROL",
        "automaker": "AUDI",
        "vehicle": "A3",
        "year_group": "2001 A 2003",
    }

    isolated = AiVisualPromptBuilder.build(card, mode=AiVisualPromptBuilder.MODE_ISOLATED)
    showcase = AiVisualPromptBuilder.build(card, mode=AiVisualPromptBuilder.MODE_SHOWCASE)
    pair = AiVisualPromptBuilder.build(card, mode=AiVisualPromptBuilder.MODE_PAIR)
    opposite = AiVisualPromptBuilder.build(card, mode=AiVisualPromptBuilder.MODE_OPPOSITE, target_side="esquerda")

    assert "transparent background" in isolated
    assert "No car" in isolated
    assert "vehicle is visual context" in showcase
    assert "product is the large, sharp protagonist" in showcase
    assert "complete right + left pair" in pair
    assert "generate only the esquerda side" in opposite


def test_placeholder_image_is_not_reference(tmp_path):
    placeholder = tmp_path / "Sem Imagem Placeholder.png"
    Image.new("RGBA", (32, 32), (255, 255, 255, 0)).save(placeholder)
    card = {
        "description": "FAROL AUDI A3 DIREITO CROMADO",
        "category": "FAROL",
        "image_path": str(placeholder),
        "source_image_path": str(placeholder),
    }

    analysis = ProductAnalyzer.analyze(card)
    prompt = AiVisualPromptBuilder.build(
        card,
        use_existing_image=True,
        mode=AiVisualPromptBuilder.MODE_ISOLATED,
        analysis=analysis,
    )

    assert analysis.has_image is False
    assert analysis.has_reference is False
    assert "no product image reference is available" in prompt
    assert "strict visual reference" not in prompt


def test_corrupted_or_empty_image_is_not_reference(tmp_path):
    broken = tmp_path / "produto.jpg"
    broken.write_bytes(b"")
    card = {
        "description": "FAROL AUDI A3 DIREITO CROMADO",
        "category": "FAROL",
        "image_path": str(broken),
    }

    analysis = ProductAnalyzer.analyze(card)
    prompt = AiVisualPromptBuilder.build(card, use_existing_image=True, mode=AiVisualPromptBuilder.MODE_ISOLATED)

    assert analysis.has_reference is False
    assert "no product image reference is available" in prompt


def test_vehicle_year_reference_uses_latest_year_from_range():
    card = {
        "description": "GRADE AUDI A4 1994 A 1998",
        "category": "GRADE",
        "automaker": "AUDI",
        "vehicle": "A4",
        "year_group": "1994 A 1998",
    }

    prompt = AiVisualPromptBuilder.build(card, mode=AiVisualPromptBuilder.MODE_SHOWCASE)
    vehicle_prompt = AiVisualPromptBuilder.build_vehicle_prompt("Citroen", "C4 Cactus", "2019-2022")

    assert "Vehicle: AUDI A4." in prompt
    assert "Target model year: 1998." in prompt
    assert "Use the official 1998 production model as the visual reference." in prompt
    assert "Do not use any newer generation." in prompt
    assert "Vehicle: Citroen C4 Cactus." in vehicle_prompt
    assert "Target model year: 2022." in vehicle_prompt
    assert "2019-2022" not in vehicle_prompt


def test_vehicle_prompt_without_year_uses_latest_official_generation():
    prompt = AiVisualPromptBuilder.build_vehicle_prompt("Volkswagen", "Gol")

    assert "Volkswagen Gol - Latest official production generation" in prompt
    assert "Target model year: not informed." in prompt
    assert "do not use an older model" in prompt


def test_global_vehicle_year_rule_supports_single_year():
    prompt = AiVisualPromptBuilder.build_vehicle_prompt("Toyota", "Corolla", "2016")

    assert "Vehicle: Toyota Corolla." in prompt
    assert "Target model year: 2016." in prompt
    assert "official 2016 production model" in prompt
    assert "Latest official production generation" not in prompt


def test_global_vehicle_year_rule_supports_multiple_range_formats():
    cases = [
        ("Volkswagen", "Gol", "2009-2012", "2012"),
        ("Toyota", "Hilux", "2005/2011", "2011"),
        ("Honda", "Civic", "2001 até 2003", "2003"),
        ("BMW", "X1", "2012–2015", "2015"),
    ]

    for automaker, vehicle, year_group, target_year in cases:
        prompt = AiVisualPromptBuilder.build_vehicle_prompt(automaker, vehicle, year_group)
        assert f"Target model year: {target_year}." in prompt
        assert f"official {target_year} production model" in prompt
        assert "Do not use any newer generation." in prompt


def test_global_vehicle_year_rule_prioritizes_ranges_over_single_years():
    prompt = AiVisualPromptBuilder.build(
        {
            "description": "PARACHOQUE COROLLA 2015-2017",
            "category": "PARACHOQUE",
            "automaker": "TOYOTA",
            "vehicle": "COROLLA",
            "year_group": "2016",
        },
        mode=AiVisualPromptBuilder.MODE_SHOWCASE,
    )

    assert "Target model year: 2017." in prompt
    assert "official 2017 production model" in prompt


def test_logo_prompt_preserves_official_branding_rules():
    prompt = AiVisualPromptBuilder.build_brand_logo_prompt("AUDI")

    assert "Official manufacturer logo" in prompt
    assert "official branding" in prompt
    assert "transparent background" in prompt
    assert "no redesign" in prompt
    assert "no fake logo" in prompt


def test_side_detection_uses_description_not_category():
    analysis = ProductAnalyzer.analyze(
        {
            "description": "GRADE CENTRAL PARACHOQUE AUDI A4",
            "category": "GRADE DIREITA",
        },
        has_image=False,
    )

    assert analysis.has_side is False
    assert analysis.supports_pair is False


def test_all_prompt_modes_share_premium_quality_standard():
    card = {
        "description": "FAROL AUDI A3 2001 A 2003 DIREITO CROMADO",
        "category": "FAROL",
        "automaker": "AUDI",
        "vehicle": "A3",
    }
    modes = [
        AiVisualPromptBuilder.MODE_ISOLATED,
        AiVisualPromptBuilder.MODE_SHOWCASE,
        AiVisualPromptBuilder.MODE_PAIR,
        AiVisualPromptBuilder.MODE_OPPOSITE,
    ]

    for mode in modes:
        prompt = AiVisualPromptBuilder.build(card, mode=mode, target_side="esquerda")
        assert "Shared quality standard" in prompt
        assert "improved studio lighting" in prompt
        assert "reduced noise" in prompt


def test_transparent_png_stays_transparent_in_ai_and_asset_paths(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGBA", (16, 16), (10, 20, 30, 0)).save(source)
    output = tmp_path / "ai.png"

    AiVisualService._save_catalog_ready_image(source.read_bytes(), output)
    with Image.open(output) as image:
        assert image.mode == "RGBA"
        assert image.getpixel((0, 0))[3] == 0

    stored = ImageEngine.store_standard_image(source, tmp_path / "assets", "produto.jpg")
    with Image.open(stored) as image:
        assert stored.suffix == ".png"
        assert image.mode == "RGBA"
        assert image.getpixel((0, 0))[3] == 0
