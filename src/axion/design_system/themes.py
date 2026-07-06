from dataclasses import dataclass


@dataclass(frozen=True)
class ThemeTokens:
    name: str
    background: str
    surface: str
    primary: str
    secondary: str
    accent: str
    text: str
    muted_text: str
    border: str
    hero_gradient: tuple[str, str]
    card_radius: int
    page_margin: int
    font_title: str
    font_body: str


EXECUTIVE = ThemeTokens("Executive", "#0B0F14", "#111827", "#E5E7EB", "#9CA3AF", "#C9A227", "#F9FAFB", "#CBD5E1", "#263241", ("#0B0F14", "#1F2937"), 18, 42, "Montserrat", "Inter")
MOTORSPORT = ThemeTokens("Motorsport", "#0A0A0A", "#151515", "#FFFFFF", "#C7C7C7", "#E10600", "#FFFFFF", "#B5B5B5", "#2B2B2B", ("#050505", "#1A1A1A"), 10, 36, "Oswald", "Inter")
LUXURY = ThemeTokens("Luxury", "#120D0A", "#1E1712", "#F5E6C8", "#BFA46F", "#D4AF37", "#FFF8EC", "#D7C7A7", "#3A2B1E", ("#120D0A", "#2A1E15"), 24, 48, "Playfair Display", "Inter")
MINIMAL = ThemeTokens("Minimal", "#FFFFFF", "#F8FAFC", "#111827", "#475569", "#2563EB", "#111827", "#64748B", "#E2E8F0", ("#FFFFFF", "#F1F5F9"), 14, 40, "Inter", "Inter")

THEMES = {theme.name.lower(): theme for theme in (EXECUTIVE, MOTORSPORT, LUXURY, MINIMAL)}


def get_theme(name: str) -> ThemeTokens:
    key = name.strip().lower()
    if key not in THEMES:
        raise ValueError(f"Unknown AXION theme '{name}'. Available themes: {', '.join(sorted(THEMES))}")
    return THEMES[key]
