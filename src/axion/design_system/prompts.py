from dataclasses import dataclass
from enum import Enum


class VehicleView(str, Enum):
    FRONT = "front"
    REAR = "rear"
    SIDE = "side"
    THREE_QUARTER_FRONT = "three_quarter_front"
    THREE_QUARTER_REAR = "three_quarter_rear"
    INTERIOR_DASHBOARD = "interior_dashboard"
    INTERIOR_SEATS = "interior_seats"
    ENGINE = "engine"
    PART = "part"


@dataclass(frozen=True)
class VehiclePromptRequest:
    vehicle: str
    view: VehicleView
    color: str = "factory neutral color"
    style: str = "premium automotive catalog photography"


NEGATIVE_BACKGROUND_PROMPT = (
    "no background, transparent background, alpha channel, isolated subject, "
    "no floor, no wall, no studio backdrop, no scenery, no road, no garage, "
    "no city, no sky, no showroom, no text, no logo, no watermark"
)


def build_vehicle_png_prompt(request: VehiclePromptRequest) -> str:
    return (
        f"Create a high-end professional automotive catalog image of a {request.vehicle}. "
        f"View: {request.view.value}. "
        f"Color: {request.color}. "
        f"Style: {request.style}. "
        "The vehicle must be perfectly isolated as a transparent PNG asset for use in a PDF hero section. "
        "Use realistic proportions, clean reflections, premium commercial lighting, sharp edges, "
        "accurate automotive materials, detailed paint, glass, wheels, tires, headlights and trim. "
        "The object must be centered, fully visible, not cropped, with natural perspective and consistent studio lighting. "
        f"Strict requirements: {NEGATIVE_BACKGROUND_PROMPT}. "
        "Output must be PNG with transparent alpha background."
    )


def build_prompt_matrix(vehicle: str, color: str = "factory neutral color") -> dict[str, str]:
    return {
        view.value: build_vehicle_png_prompt(
            VehiclePromptRequest(vehicle=vehicle, view=view, color=color)
        )
        for view in VehicleView
    }
