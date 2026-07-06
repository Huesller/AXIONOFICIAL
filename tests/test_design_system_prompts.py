from axion.design_system import VehiclePromptRequest, VehicleView, build_prompt_matrix, build_vehicle_png_prompt, get_theme


def test_vehicle_prompt_requires_transparent_png():
    prompt = build_vehicle_png_prompt(
        VehiclePromptRequest(vehicle="BMW M3 Competition", view=VehicleView.THREE_QUARTER_FRONT)
    )

    assert "transparent PNG" in prompt
    assert "alpha" in prompt
    assert "no background" in prompt
    assert "no floor" in prompt
    assert "no showroom" in prompt


def test_prompt_matrix_contains_all_vehicle_views():
    matrix = build_prompt_matrix("Porsche 911 Turbo S")

    assert "front" in matrix
    assert "rear" in matrix
    assert "side" in matrix
    assert "three_quarter_front" in matrix
    assert "engine" in matrix


def test_theme_registry_loads_premium_themes():
    assert get_theme("Executive").accent == "#C9A227"
    assert get_theme("Motorsport").accent == "#E10600"
    assert get_theme("Luxury").card_radius == 24
    assert get_theme("Minimal").background == "#FFFFFF"
