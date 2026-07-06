from axion.services.pdf.pdf_service import PdfService
from axion.services.pdf.composition import (
    CURRENT_CLIENT_PROFILE_ID,
    DEFAULT_PROFILE_ID,
    CatalogCompositionProfileRegistry,
    CatalogCompositionProfileRepository,
    CatalogPolicy,
    CompositionProfile,
    ImageStrategy,
    LayoutStrategy,
    LiveCatalogComposer,
    PromptProfile,
    build_default_registry,
    safe_profile_id,
)

__all__ = [
    "PdfService",
    "PreviewService",
    "CatalogPolicy",
    "CompositionProfile",
    "ImageStrategy",
    "LayoutStrategy",
    "PromptProfile",
    "CatalogCompositionProfileRegistry",
    "CatalogCompositionProfileRepository",
    "LiveCatalogComposer",
    "DEFAULT_PROFILE_ID",
    "CURRENT_CLIENT_PROFILE_ID",
    "build_default_registry",
    "safe_profile_id",
]


def __getattr__(name: str):
    if name == "PreviewService":
        from axion.services.pdf.preview_service import PreviewService

        return PreviewService
    raise AttributeError(f"module 'axion.services.pdf' has no attribute {name!r}")
