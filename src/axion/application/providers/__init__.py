from __future__ import annotations

from axion.application.providers.core import register_core_providers
from axion.application.providers.engines import register_engine_providers
from axion.application.providers.plugins import register_plugin_providers
from axion.application.providers.services import register_service_providers

__all__ = [
    "register_core_providers",
    "register_engine_providers",
    "register_plugin_providers",
    "register_service_providers",
]
