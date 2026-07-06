from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from axion.config.settings import SETTINGS

_LOGGER_CONFIGURED = False


def configure_logging(level: int = logging.INFO) -> None:
    global _LOGGER_CONFIGURED
    if _LOGGER_CONFIGURED:
        return

    SETTINGS.logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = Path(SETTINGS.logs_dir) / "axion.log"

    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")

    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=1_000_000,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    root_logger = logging.getLogger("axion")
    root_logger.setLevel(level)
    root_logger.propagate = False

    if not root_logger.handlers:
        root_logger.addHandler(file_handler)
        root_logger.addHandler(console_handler)

    _LOGGER_CONFIGURED = True


def get_logger(name: str = "axion") -> logging.Logger:
    configure_logging()
    if name == "axion" or name.startswith("axion."):
        return logging.getLogger(name)
    return logging.getLogger(f"axion.{name}")
