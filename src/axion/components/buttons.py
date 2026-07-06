from __future__ import annotations

from PySide6.QtWidgets import QPushButton


class AxButton(QPushButton):
    def __init__(self, text: str, variant: str = "primary") -> None:
        super().__init__(text)
        self.setObjectName("primaryButton" if variant == "primary" else "secondaryButton")
