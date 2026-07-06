from __future__ import annotations

from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout


class AxCard(QFrame):
    def __init__(self, title: str = "", text: str = "") -> None:
        super().__init__()
        self.setObjectName("axCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(10)
        if title:
            title_label = QLabel(title)
            title_label.setObjectName("sectionTitle")
            layout.addWidget(title_label)
        if text:
            text_label = QLabel(text)
            text_label.setObjectName("panelText")
            text_label.setWordWrap(True)
            layout.addWidget(text_label)
        layout.addStretch()
