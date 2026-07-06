from __future__ import annotations

from PySide6.QtWidgets import QLineEdit


class AxInput(QLineEdit):
    def __init__(self, placeholder: str = "") -> None:
        super().__init__()
        self.setPlaceholderText(placeholder)
