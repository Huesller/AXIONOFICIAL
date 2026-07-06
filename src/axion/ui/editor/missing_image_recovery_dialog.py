from __future__ import annotations

import os
import webbrowser
from pathlib import Path

from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from axion.engines.asset_engine import ImageEngine


class ImageDropCard(QFrame):
    image_dropped = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event) -> None:
        if self._first_image_path(event.mimeData()):
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:
        if self._first_image_path(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:
        path = self._first_image_path(event.mimeData())
        if not path:
            event.ignore()
            return
        self.image_dropped.emit(path)
        event.acceptProposedAction()

    @staticmethod
    def _first_image_path(mime_data) -> str:
        for url in mime_data.urls():
            if not url.isLocalFile():
                continue
            path = Path(url.toLocalFile())
            if path.suffix.lower() in ImageEngine.EXTENSIONS:
                return str(path)
        return ""


class MissingImageRecoveryDialog(QDialog):
    image_applied = Signal(str, str)

    def __init__(
        self,
        entries: list[dict],
        project_dir: Path,
        html_report: Path,
        csv_report: Path,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.entries = entries
        self.project_dir = Path(project_dir)
        self.html_report = Path(html_report)
        self.csv_report = Path(csv_report)
        self.applied_count = 0
        self._applied_uids: set[str] = set()
        self._engine = ImageEngine()
        self._summary: QLabel | None = None
        self.setObjectName("axionDialog")
        self.setWindowTitle("AXION - Recuperacao de imagens")
        self.resize(1080, 760)
        self.setMinimumSize(860, 620)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(14)

        title = QLabel("GERAR IMAGENS FALTANTES POR IA / WEB")
        title.setObjectName("imageRecoveryTitle")
        root.addWidget(title)

        self._summary = QLabel()
        self._summary.setObjectName("imageRecoverySummary")
        self._summary.setWordWrap(True)
        root.addWidget(self._summary)
        self._update_summary()

        note = QLabel(
            "Modo assistido seguro: copie as informacoes em um clique, pesquise ou gere "
            "a imagem fora do AXION e arraste o arquivo validado direto para o card."
        )
        note.setObjectName("imageRecoveryNote")
        note.setWordWrap(True)
        root.addWidget(note)

        report_row = QHBoxLayout()
        open_report = QPushButton("Abrir relatorio HTML")
        open_report.setObjectName("secondaryButton")
        open_report.clicked.connect(lambda: self._open_path(self.html_report))
        open_folder = QPushButton("Abrir pasta de relatorios")
        open_folder.setObjectName("secondaryButton")
        open_folder.clicked.connect(lambda: self._open_path(self.csv_report.parent))
        report_row.addWidget(open_report)
        report_row.addWidget(open_folder)
        report_row.addStretch()
        root.addLayout(report_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setObjectName("imageRecoveryScroll")
        content = QWidget()
        content.setObjectName("imageRecoveryContent")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(4, 4, 8, 4)
        content_layout.setSpacing(12)
        for index, entry in enumerate(self.entries, start=1):
            content_layout.addWidget(self._entry_card(index, entry))
        content_layout.addStretch()
        scroll.setWidget(content)
        root.addWidget(scroll, stretch=1)

        close_row = QHBoxLayout()
        close_row.addStretch()
        close_button = QPushButton("Concluir")
        close_button.setObjectName("primaryButton")
        close_button.clicked.connect(self.accept)
        close_row.addWidget(close_button)
        root.addLayout(close_row)

    def _entry_card(self, index: int, entry: dict) -> QFrame:
        card = entry["card"]
        frame = ImageDropCard()
        frame.setObjectName("imageRecoveryCard")
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(16)

        preview = QLabel("SEM\nIMAGEM")
        preview.setObjectName("imageRecoveryPreview")
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview.setFixedSize(132, 96)
        layout.addWidget(preview)

        info = QVBoxLayout()
        code = entry.get("codigo_interno") or entry.get("codigo_fabricante") or f"Item {index}"
        code_label = QLabel(f"{index:03d}  |  Codigo interno {code}")
        code_label.setObjectName("imageRecoveryCode")
        info.addWidget(code_label)

        description = QLabel(entry.get("descricao") or "Produto sem descricao")
        description.setObjectName("imageRecoveryDescription")
        description.setWordWrap(True)
        info.addWidget(description)

        meta = QLabel(
            f"Fabricante: {entry.get('codigo_fabricante') or '-'}   |   "
            f"Marca: {entry.get('marca') or '-'}   |   "
            f"Montadora: {entry.get('montadora') or '-'}   |   "
            f"Aplicacao: {entry.get('aplicacao') or '-'}"
        )
        meta.setObjectName("imageRecoveryMeta")
        meta.setWordWrap(True)
        info.addWidget(meta)

        query = QLabel(f"Consulta sugerida: {entry.get('query') or '-'}")
        query.setObjectName("imageRecoveryQuery")
        query.setWordWrap(True)
        info.addWidget(query)

        state = QLabel("Pendente de imagem")
        state.setObjectName("imageRecoveryState")
        info.addWidget(state)
        layout.addLayout(info, stretch=1)

        actions = QVBoxLayout()
        copy_buttons = (
            ("Copiar descricao", entry.get("descricao") or ""),
            ("Copiar Codigo Fabricante", entry.get("codigo_fabricante") or ""),
            ("Copiar Codigo Interno", entry.get("codigo_interno") or ""),
        )
        for label, value in copy_buttons:
            button = QPushButton(label)
            button.setObjectName("copyButton")
            button.clicked.connect(lambda checked=False, text=value: self._copy_text(text))
            actions.addWidget(button)

        copy_prompt = QPushButton("Copiar Prompt IA")
        copy_prompt.setObjectName("copyButton")
        copy_prompt.clicked.connect(lambda checked=False, text=entry.get("prompt_ia") or "": self._copy_text(text))
        actions.addWidget(copy_prompt)

        for label, key in (
            ("Pesquisar Google", "google_imagens"),
        ):
            button = QPushButton(label)
            button.setObjectName("secondaryButton")
            button.clicked.connect(lambda checked=False, url=entry.get(key, ""): webbrowser.open(url))
            actions.addWidget(button)

        ia_button = QPushButton("Abrir IA")
        ia_button.setObjectName("primaryButton")
        ia_menu = QMenu(ia_button)
        for label, key in (
            ("ChatGPT", "ia_chatgpt"),
            ("Gemini", "ia_gemini"),
            ("Ideogram", "ia_ideogram"),
            ("Flux", "ia_flux"),
        ):
            action = ia_menu.addAction(label)
            action.triggered.connect(lambda checked=False, url=entry.get(key, ""): webbrowser.open(url))
        ia_button.setMenu(ia_menu)
        actions.addWidget(ia_button)

        import_button = QPushButton("Importar imagem local")
        import_button.setObjectName("primaryButton")
        import_button.clicked.connect(
            lambda checked=False, c=card, p=preview, s=state, b=import_button: self._import_image(c, p, s, b)
        )
        actions.addWidget(import_button)
        actions.addStretch()
        layout.addLayout(actions)
        frame.image_dropped.connect(
            lambda path, c=card, p=preview, s=state, b=import_button: self._apply_image_path(Path(path), c, p, s, b)
        )
        return frame

    def _import_image(
        self,
        card: dict,
        preview: QLabel,
        state: QLabel,
        import_button: QPushButton,
    ) -> None:
        source, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar imagem validada",
            "",
            "Imagens (*.jpg *.jpeg *.png *.webp *.jfif *.bmp)",
        )
        if not source:
            return
        self._apply_image_path(Path(source), card, preview, state, import_button)

    def _apply_image_path(
        self,
        source: Path,
        card: dict,
        preview: QLabel,
        state: QLabel,
        import_button: QPushButton,
    ) -> None:
        try:
            destination = self._engine.import_for_card(source, self.project_dir, card)
        except Exception as exc:
            QMessageBox.critical(self, "Imagem nao aplicada", str(exc))
            return

        pixmap = QPixmap(str(destination))
        if not pixmap.isNull():
            preview.setText("")
            preview.setPixmap(
                pixmap.scaled(
                    preview.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        state.setText("Imagem aplicada ao produto")
        state.setProperty("applied", True)
        state.style().unpolish(state)
        state.style().polish(state)
        import_button.setText("Substituir imagem")
        card_uid = str(card.get("__uid") or id(card))
        if card_uid not in self._applied_uids:
            self._applied_uids.add(card_uid)
            self.applied_count += 1
        self._update_summary()
        self.image_applied.emit(str(card.get("__uid") or ""), str(destination))

    @staticmethod
    def _copy_text(text: str) -> None:
        QApplication.clipboard().setText(str(text or ""))

    def _update_summary(self) -> None:
        if self._summary is None:
            return
        pending = max(0, len(self.entries) - self.applied_count)
        self._summary.setText(
            f"{len(self.entries)} imagens faltantes encontradas  |  "
            f"{self.applied_count} aplicadas nesta sessao  |  {pending} pendentes"
        )

    @staticmethod
    def _open_path(path: Path) -> None:
        try:
            if os.name == "nt":
                os.startfile(str(path))  # type: ignore[attr-defined]
                return
        except Exception:
            pass
        try:
            webbrowser.open(path.as_uri())
        except Exception:
            return
