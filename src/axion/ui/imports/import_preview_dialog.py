from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from axion.services.importers.import_preview_service import ImportPreviewResult


class ImportPreviewDialog(QDialog):
    """Prévia objetiva antes de gravar dados no projeto."""

    def __init__(self, preview: ImportPreviewResult, parent=None) -> None:
        super().__init__(parent)
        self.preview = preview
        self.setWindowTitle("Pré-importação AXION")
        self.setMinimumSize(980, 680)
        self.setModal(True)
        self._accepted = False
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 24, 26, 24)
        root.setSpacing(16)

        title = QLabel("Prévia da importação")
        title.setObjectName("brandTitle")
        root.addWidget(title)

        subtitle = QLabel(f"{self.preview.source_type} • {self.preview.source_path.name}")
        subtitle.setObjectName("panelText")
        root.addWidget(subtitle)

        root.addLayout(self._summary_row())
        root.addWidget(self._field_box())
        root.addWidget(self._warnings_box())
        root.addWidget(self._table(), stretch=1)
        root.addLayout(self._actions())

    def _summary_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(12)
        cards = [
            ("Produtos", self.preview.total_products),
            ("Novos", self.preview.new_products),
            ("Atualizações", self.preview.update_products),
            ("Duplicados", self.preview.duplicate_codes),
            ("Sem imagem", self.preview.missing_images),
            ("Imagens no pacote", self.preview.image_files),
        ]
        for label, value in cards:
            frame = QFrame()
            frame.setObjectName("statCard")
            layout = QVBoxLayout(frame)
            value_label = QLabel(str(value))
            value_label.setObjectName("statValue")
            text_label = QLabel(label)
            text_label.setObjectName("statLabel")
            layout.addWidget(value_label)
            layout.addWidget(text_label)
            row.addWidget(frame)
        return row

    def _field_box(self) -> QFrame:
        box = QFrame()
        box.setObjectName("editorSidePanel")
        layout = QVBoxLayout(box)
        label = QLabel("Campos detectados")
        label.setObjectName("sectionTitle")
        fields = QLabel(" • ".join(self.preview.mapped_fields) if self.preview.mapped_fields else "Nenhum campo reconhecido.")
        fields.setWordWrap(True)
        fields.setObjectName("panelText")
        layout.addWidget(label)
        layout.addWidget(fields)
        return box

    def _warnings_box(self) -> QFrame:
        box = QFrame()
        box.setObjectName("editorSidePanel")
        layout = QVBoxLayout(box)
        label = QLabel("Validação")
        label.setObjectName("sectionTitle")
        text = "\n".join([f"⚠ {warning}" for warning in self.preview.warnings]) or "✓ Importação permitida."
        warnings = QLabel(text)
        warnings.setWordWrap(True)
        warnings.setObjectName("panelText")
        layout.addWidget(label)
        layout.addWidget(warnings)
        return box

    def _table(self) -> QTableWidget:
        products = self.preview.products[:80]
        table = QTableWidget(len(products), 6)
        table.setHorizontalHeaderLabels(["Código", "Descrição", "Marca", "Montadora", "Veículo", "Categoria"])
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.verticalHeader().setVisible(False)
        for row, product in enumerate(products):
            values = [
                product.code,
                product.description,
                product.brand,
                product.automaker,
                product.vehicle,
                product.category,
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                table.setItem(row, col, item)
        table.resizeColumnsToContents()
        return table

    def _actions(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addStretch()
        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setObjectName("secondaryButton")
        cancel_btn.clicked.connect(self.reject)
        import_btn = QPushButton("Importar / Atualizar")
        import_btn.setObjectName("primaryButton")
        import_btn.setEnabled(self.preview.can_import)
        import_btn.clicked.connect(self.accept)
        row.addWidget(cancel_btn)
        row.addWidget(import_btn)
        return row
