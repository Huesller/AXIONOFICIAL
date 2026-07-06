from __future__ import annotations

import os
import re
import webbrowser
from pathlib import Path
from urllib.parse import quote_plus

from PySide6.QtCore import QMimeData, QObject, QRunnable, QThreadPool, QTimer, QUrl, Signal, Slot, Qt
from PySide6.QtGui import QColor, QDrag, QPainter, QPixmap, QPixmapCache
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QProgressDialog,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from axion.engines.asset_engine import ImageEngine
from axion.services.ai_visual import AiVisualService, ProductAnalyzer
from axion.services.ai_visual.prompt_builder import AiVisualPromptBuilder


class VisualImageDropCard(QFrame):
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


class DraggableImageLabel(QLabel):
    """Thumbnail arrastável para usar como referência em IA externa."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.image_path: Path | None = None
        self._drag_start_pos = None

    def set_image_path(self, path: Path | None) -> None:
        self.image_path = path if path and path.exists() else None

    def paintEvent(self, event) -> None:  # noqa: N802
        pixmap = self.pixmap()
        if pixmap and not pixmap.isNull() and pixmap.hasAlphaChannel():
            painter = QPainter(self)
            painter.fillRect(self.rect(), QColor("#FFFFFF"))
            tile = 10
            light = QColor("#F8FAFC")
            dark = QColor("#E5E7EB")
            for y in range(0, self.height(), tile):
                for x in range(0, self.width(), tile):
                    painter.fillRect(x, y, tile, tile, dark if ((x // tile) + (y // tile)) % 2 else light)
            painter.end()
        super().paintEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start_pos = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if not self.image_path or not self.image_path.exists():
            super().mouseMoveEvent(event)
            return
        if not (event.buttons() & Qt.MouseButton.LeftButton):
            super().mouseMoveEvent(event)
            return
        if self._drag_start_pos is not None:
            distance = (event.position().toPoint() - self._drag_start_pos).manhattanLength()
            if distance < 8:
                return

        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(self.image_path))])
        mime.setText(str(self.image_path))

        drag = QDrag(self)
        drag.setMimeData(mime)
        current_pixmap = self.pixmap()
        if current_pixmap and not current_pixmap.isNull():
            drag.setPixmap(current_pixmap.scaled(96, 72, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        drag.exec(Qt.DropAction.CopyAction)


class _AssetJobSignals(QObject):
    finished = Signal(str, dict, str)
    failed = Signal(str)


class _AssetJob(QRunnable):
    def __init__(self, mode: str, engine: ImageEngine, cards: list[dict], project_dir: Path, option: str) -> None:
        super().__init__()
        self.mode = mode
        self.engine = engine
        self.cards = cards
        self.project_dir = project_dir
        self.option = option
        self.signals = _AssetJobSignals()

    @Slot()
    def run(self) -> None:
        try:
            if self.mode == "migrate":
                result = self.engine.migrate_cards_to_asset_library(
                    self.cards,
                    self.project_dir,
                    save_mode=self.option,
                )
                self.signals.finished.emit(self.mode, result, "")
                return
            if self.mode == "export":
                export_dir = self.engine.export_cards_images(
                    self.cards,
                    self.project_dir,
                    naming=self.option,
                )
                self.signals.finished.emit(self.mode, {"exported_to": str(export_dir)}, str(export_dir))
                return
            raise ValueError(f"Operação desconhecida: {self.mode}")
        except Exception as exc:
            self.signals.failed.emit(str(exc))


class VisualEditorDialog(QDialog):
    """Editor visual manual da AXION, sem API paga.

    Otimização V6.2.1:
    - não renderiza milhares de widgets ao abrir;
    - prompt fica oculto e cacheado;
    - copiar prompt não dispara refresh do preview;
    - importar/substituir atualiza só o card afetado;
    - thumbnail pode ser arrastada para IA externa como referência.
    """

    image_applied = Signal(str, str)
    image_removed = Signal(str)
    selected_requested = Signal(str)

    def __init__(
        self,
        cards: list[dict],
        project_dir: Path,
        initial_uid: str | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.cards = cards
        self.project_dir = Path(project_dir)
        self.initial_uid = str(initial_uid or "")
        self._engine = ImageEngine()
        self._prompt_service = AiVisualService()
        self._summary: QLabel | None = None
        self._search_input: QLineEdit | None = None
        self._filter_combo: QComboBox | None = None
        self._content_layout: QVBoxLayout | None = None
        self._render_limit = 36
        self._render_step = 36
        self._prompt_cache: dict[tuple[str, bool, str, str], str] = {}
        self._image_exists_cache: dict[str, bool] = {}
        self._asset_job_pool = QThreadPool.globalInstance()
        self._asset_progress: QProgressDialog | None = None
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(180)
        self._refresh_timer.timeout.connect(self._refresh_cards)
        self.setObjectName("axionDialog")
        self.setWindowTitle("AXION - Editor Visual")
        self.setMinimumSize(900, 640)
        self._build_ui()
        self._fit_to_available_screen()

    def _fit_to_available_screen(self) -> None:
        screen = None
        if self.parentWidget() and self.parentWidget().windowHandle():
            screen = self.parentWidget().windowHandle().screen()
        screen = screen or QApplication.primaryScreen()
        if screen is None:
            self.resize(1180, 800)
            return
        available = screen.availableGeometry()
        width = min(max(self.minimumWidth(), int(available.width() * 0.90)), max(self.minimumWidth(), available.width() - 24))
        height = min(max(self.minimumHeight(), int(available.height() * 0.88)), max(self.minimumHeight(), available.height() - 24))
        x = available.x() + max(0, (available.width() - width) // 2)
        y = available.y() + max(0, (available.height() - height) // 2)
        self.setGeometry(x, y, width, height)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(12)

        title = QLabel("EDITOR VISUAL")
        title.setObjectName("imageRecoveryTitle")
        root.addWidget(title)

        note = QLabel(
            "Escolha a acao visual, arraste a imagem atual para sua IA externa quando houver referencia e importe "
            "a imagem final validada. Nenhuma API paga e usada aqui."
        )
        note.setObjectName("imageRecoveryNote")
        note.setWordWrap(True)
        root.addWidget(note)

        toolbar = QHBoxLayout()
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("Buscar código, fabricante, descrição, veículo, categoria...")
        self._search_input.textChanged.connect(self._schedule_refresh)
        toolbar.addWidget(self._search_input, stretch=1)

        self._filter_combo = QComboBox()
        self._filter_combo.setObjectName("inspectorCombo")
        self._filter_combo.addItems(["Todos", "Sem imagem", "Com imagem", "Originais", "Substituídos", "Prompt usado"])
        self._filter_combo.currentTextChanged.connect(self._schedule_refresh)
        toolbar.addWidget(self._filter_combo)

        migrate_button = QPushButton("Migrar assets")
        migrate_button.setObjectName("secondaryButton")
        migrate_button.clicked.connect(self._migrate_assets_dialog)
        toolbar.addWidget(migrate_button)

        export_button = QPushButton("Exportar imagens")
        export_button.setObjectName("secondaryButton")
        export_button.clicked.connect(self._export_images_dialog)
        toolbar.addWidget(export_button)

        close = QPushButton("Concluir")
        close.setObjectName("primaryButton")
        close.clicked.connect(self.accept)
        toolbar.addWidget(close)
        root.addLayout(toolbar)

        self._summary = QLabel()
        self._summary.setObjectName("imageRecoverySummary")
        self._summary.setWordWrap(True)
        root.addWidget(self._summary)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setObjectName("imageRecoveryScroll")
        content = QWidget()
        content.setObjectName("imageRecoveryContent")
        self._content_layout = QVBoxLayout(content)
        self._content_layout.setContentsMargins(4, 4, 8, 4)
        self._content_layout.setSpacing(10)
        scroll.setWidget(content)
        root.addWidget(scroll, stretch=1)

        self._refresh_cards()
        if self.initial_uid:
            self._select_uid(self.initial_uid)

    def _schedule_refresh(self) -> None:
        self._render_limit = 36
        self._refresh_timer.start()

    def _refresh_cards(self) -> None:
        if self._content_layout is None:
            return

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self._clear_layout(self._content_layout)
            visible = self._filtered_cards()
            total = len(self.cards)
            with_image = sum(1 for card in self.cards if self._has_image(card))
            replaced = sum(1 for card in self.cards if card.get("visual_status") == "substituida")
            original = sum(1 for card in self.cards if self._has_image(card) and card.get("visual_status") != "substituida")
            prompts = sum(1 for card in self.cards if card.get("visual_prompt_copied") or card.get("ai_visual_prompt"))
            if self._summary is not None:
                limit_text = f" | Exibindo {min(len(visible), self._render_limit)} de {len(visible)}" if len(visible) > self._render_limit else ""
                self._summary.setText(
                    f"Produtos: {total} | Com imagem: {with_image} | Sem imagem: {total - with_image} | "
                    f"Originais: {original} | Substituídos: {replaced} | Prompts usados: {prompts}{limit_text}"
                )

            for index, card in enumerate(visible[: self._render_limit], start=1):
                self._content_layout.addWidget(self._entry_card(index, card))

            if len(visible) > self._render_limit:
                more = QPushButton(f"Carregar mais {min(self._render_step, len(visible) - self._render_limit)} produtos")
                more.setObjectName("secondaryButton")
                more.clicked.connect(self._load_more)
                self._content_layout.addWidget(more)

            if not visible:
                empty = QLabel("Nenhum produto encontrado para este filtro.")
                empty.setObjectName("emptyState")
                empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self._content_layout.addWidget(empty)

            self._content_layout.addStretch()
        finally:
            QApplication.restoreOverrideCursor()

    def _load_more(self) -> None:
        self._render_limit += self._render_step
        self._refresh_cards()

    def _filtered_cards(self) -> list[dict]:
        query = (self._search_input.text() if self._search_input else "").strip().lower()
        filter_value = self._filter_combo.currentText() if self._filter_combo else "Todos"
        result: list[dict] = []
        for card in self.cards:
            has_image = self._has_image(card)
            status = str(card.get("visual_status") or "")
            if filter_value == "Sem imagem" and has_image:
                continue
            if filter_value == "Com imagem" and not has_image:
                continue
            if filter_value == "Originais" and (not has_image or status == "substituida"):
                continue
            if filter_value == "Substituídos" and status != "substituida":
                continue
            if filter_value == "Prompt usado" and not (card.get("ai_visual_prompt") or card.get("visual_prompt_copied")):
                continue
            if query:
                haystack = " ".join(
                    str(card.get(key) or "")
                    for key in (
                        "code",
                        "manufacturer_code",
                        "description",
                        "brand",
                        "automaker",
                        "vehicle",
                        "category",
                        "year_group",
                    )
                ).lower()
                if query not in haystack:
                    continue
            result.append(card)

        selected = []
        if self.initial_uid:
            for card in result:
                if str(card.get("__uid") or "") == self.initial_uid:
                    selected.append(card)
                    break
        rest = [card for card in result if str(card.get("__uid") or "") != self.initial_uid]
        return selected + rest

    def _entry_card(self, index: int, card: dict) -> QFrame:
        frame = VisualImageDropCard()
        frame.setObjectName("imageRecoveryCard")
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(14)

        preview = DraggableImageLabel()
        preview.setObjectName("imageRecoveryPreview")
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview.setFixedSize(150, 112)
        self._set_preview(preview, card)
        layout.addWidget(preview)

        info = QVBoxLayout()
        info.setSpacing(6)
        code = str(card.get("code") or "").strip()
        manufacturer = str(card.get("manufacturer_code") or "").strip()
        title = QLabel(f"{index:03d} | Código interno {code or '-'} | Fabricante {manufacturer or '-'}")
        title.setObjectName("imageRecoveryCode")
        info.addWidget(title)

        description = QLabel(str(card.get("description") or "Produto sem descrição"))
        description.setObjectName("imageRecoveryDescription")
        description.setWordWrap(True)
        info.addWidget(description)

        meta = QLabel(
            f"Marca: {card.get('brand') or '-'}   |   "
            f"Montadora: {card.get('automaker') or '-'}   |   "
            f"Veículo: {card.get('vehicle') or '-'}   |   "
            f"Categoria: {card.get('category') or '-'}"
        )
        meta.setObjectName("imageRecoveryMeta")
        meta.setWordWrap(True)
        info.addWidget(meta)

        state = QLabel(self._status_text(card))
        state.setObjectName("imageRecoveryState")
        info.addWidget(state)

        hint = QLabel("Escolha uma acao visual; o AXION decide internamente se usa referencia.")
        hint.setObjectName("imageRecoveryMeta")
        hint.setWordWrap(True)
        info.addWidget(hint)

        button_grid = QGridLayout()
        button_grid.setHorizontalSpacing(8)
        button_grid.setVerticalSpacing(8)

        analysis = self._analysis(card)
        has_image = analysis.has_image
        next_col = 0
        next_row = 0

        def add_button(button: QPushButton, span: int = 1) -> None:
            nonlocal next_col, next_row
            button_grid.addWidget(button, next_row, next_col, 1, span)
            next_col += span
            if next_col >= 3:
                next_col = 0
                next_row += 1

        select_button = QPushButton("Selecionar")
        select_button.setObjectName("secondaryButton")
        select_button.clicked.connect(lambda checked=False, uid=str(card.get("__uid") or ""): self._select_uid(uid))
        add_button(select_button)

        isolated_button = QPushButton("Produto isolado")
        isolated_button.setObjectName("copyButton")
        isolated_button.clicked.connect(
            lambda checked=False, c=card, s=state: self._copy_prompt(c, AiVisualPromptBuilder.MODE_ISOLATED, "", s)
        )
        add_button(isolated_button)

        showcase_button = QPushButton("Showcase")
        showcase_button.setObjectName("copyButton")
        showcase_button.clicked.connect(
            lambda checked=False, c=card, s=state: self._copy_prompt(c, AiVisualPromptBuilder.MODE_SHOWCASE, "", s)
        )
        add_button(showcase_button)

        if has_image:
            enhance_button = QPushButton("Melhorar imagem")
            enhance_button.setObjectName("secondaryButton")
            enhance_button.clicked.connect(
                lambda checked=False, c=card, s=state: self._copy_prompt(c, AiVisualPromptBuilder.MODE_ENHANCE, "", s)
            )
            add_button(enhance_button)

        if analysis.supports_pair:
            pair_button = QPushButton("Gerar par")
            pair_button.setObjectName("secondaryButton")
            pair_button.clicked.connect(
                lambda checked=False, c=card, s=state: self._copy_prompt(c, AiVisualPromptBuilder.MODE_PAIR, "", s)
            )
            add_button(pair_button)

        if analysis.supports_opposite:
            opposite_button = QPushButton(f"Gerar lado oposto: {analysis.opposite_side}")
            opposite_button.setObjectName("secondaryButton")
            opposite_button.clicked.connect(
                lambda checked=False, c=card, side=analysis.opposite_side, s=state: self._copy_prompt(c, AiVisualPromptBuilder.MODE_OPPOSITE, side, s)
            )
            add_button(opposite_button)

        if has_image:
            copy_image = QPushButton("Copiar imagem")
            copy_image.setObjectName("secondaryButton")
            copy_image.clicked.connect(lambda checked=False, c=card, s=state: self._copy_reference_image(c, s))
            add_button(copy_image)

            open_image = QPushButton("Abrir imagem")
            open_image.setObjectName("secondaryButton")
            open_image.clicked.connect(lambda checked=False, c=card: self._open_image_file(c))
            add_button(open_image)

        import_button = QPushButton("Importar/Substituir")
        import_button.setObjectName("primaryButton")
        import_button.clicked.connect(lambda checked=False, c=card, p=preview, s=state: self._import_image(c, p, s))
        if next_col == 2:
            add_button(import_button)
        else:
            add_button(import_button, 2 if next_col == 1 else 3)

        info.addLayout(button_grid)
        layout.addLayout(info, stretch=1)

        frame.image_dropped.connect(lambda path, c=card, p=preview, s=state: self._apply_image_path(Path(path), c, p, s))
        return frame

    def _set_preview(self, label: QLabel, card: dict) -> None:
        path = self._display_image_path(card)
        if isinstance(label, DraggableImageLabel):
            label.set_image_path(self._reference_image_path(card) or path)
        if path and path.exists():
            pixmap = QPixmap(str(path))
            if not pixmap.isNull():
                scaled = pixmap.scaled(
                    label.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                if scaled.hasAlphaChannel():
                    scaled = self._checkerboard_preview(label, scaled)
                label.setText("")
                label.setPixmap(scaled)
                return
        label.setPixmap(QPixmap())
        label.setText("SEM\nIMAGEM")

    @staticmethod
    def _checkerboard_preview(label: QLabel, pixmap: QPixmap) -> QPixmap:
        canvas = QPixmap(label.size())
        canvas.fill(QColor("#FFFFFF"))
        painter = QPainter(canvas)
        tile = 10
        light = QColor("#F8FAFC")
        dark = QColor("#E5E7EB")
        for y in range(0, canvas.height(), tile):
            for x in range(0, canvas.width(), tile):
                painter.fillRect(x, y, tile, tile, dark if ((x // tile) + (y // tile)) % 2 else light)
        x = (canvas.width() - pixmap.width()) // 2
        y = (canvas.height() - pixmap.height()) // 2
        painter.drawPixmap(x, y, pixmap)
        painter.end()
        return canvas

    def _display_image_path(self, card: dict) -> Path | None:
        if not ProductAnalyzer.has_valid_reference(card, has_image=True):
            return None
        for key in ("thumb_path", "image_path", "source_image_path", "original_image_path", "print_image_path"):
            raw = str(card.get(key) or "").strip()
            if raw:
                path = Path(raw)
                if path.exists() and path.is_file():
                    return path
        return None

    def _reference_image_path(self, card: dict) -> Path | None:
        if not ProductAnalyzer.has_valid_reference(card, has_image=True):
            return None
        for key in ("source_image_path", "original_image_path", "print_image_path", "image_path", "thumb_path"):
            raw = str(card.get(key) or "").strip()
            if raw:
                path = Path(raw)
                if path.exists() and path.is_file():
                    return path
        return None

    def _has_image(self, card: dict) -> bool:
        raw = "|".join(str(card.get(key) or "") for key in ("image_path", "thumb_path", "source_image_path", "original_image_path", "print_image_path"))
        if raw in self._image_exists_cache:
            return self._image_exists_cache[raw]
        exists = bool(self._display_image_path(card))
        exists = ProductAnalyzer.has_valid_reference(card, has_image=exists)
        self._image_exists_cache[raw] = exists
        return exists

    def _analysis(self, card: dict):
        return self._prompt_service.analyze_card(card, has_image=self._has_image(card))

    def _status_text(self, card: dict) -> str:
        analysis = self._analysis(card)
        if not analysis.has_image:
            return "Status: sem imagem"
        status = str(card.get("visual_status") or "").strip()
        side = analysis.side
        ref = "referência disponível" if self._reference_image_path(card) else "sem referência"
        if status == "substituida":
            base = "Status: substituída"
        elif card.get("ai_visual_provider") or status == "ia":
            base = "Status: IA"
        else:
            base = "Status: original"
        return f"{base} | Lado: {side or 'não identificado'} | {ref}"

    def _build_prompt(self, card: dict, mode: str, target_side: str = "") -> str:
        uid = str(card.get("__uid") or card.get("code") or id(card))
        use_reference = self._has_image(card)
        cache_key = (uid, bool(use_reference), mode or "", target_side or "")
        cached = self._prompt_cache.get(cache_key)
        if cached:
            return cached

        prompt = self._prompt_service.build_prompt_for_card(
            card,
            use_existing_image=use_reference,
            mode=mode,
            target_side=target_side or None,
        )
        color = self._extract_product_color(str(card.get("description") or ""))
        if color:
            prompt += f"\nProduct finish/color when applicable: {color}."

        prompt = prompt[:3200]
        self._prompt_cache[cache_key] = prompt
        return prompt

    def _copy_prompt(self, card: dict, mode: str, target_side: str, state_label: QLabel | None = None) -> None:
        prompt = self._build_prompt(card, mode=mode, target_side=target_side)
        card["ai_visual_prompt"] = prompt
        card["visual_prompt_copied"] = True
        card["visual_prompt_mode"] = mode
        if mode == AiVisualPromptBuilder.MODE_PAIR:
            card["visual_pair_prompt_side"] = "kit_direito_esquerdo"
        elif target_side:
            card["visual_pair_prompt_side"] = target_side
        self._copy_text(prompt)
        if state_label is not None:
            state_label.setText(self._status_text(card) + " | prompt copiado")
        if self._summary is not None:
            self._summary.setText(self._summary.text().replace("Prompt copiado", "").strip() + " | Prompt copiado")
        # Não emite image_applied aqui. Copiar texto não pode disparar save/preview pesado.

    def _build_search_query(self, card: dict) -> str:
        parts = [
            str(card.get("manufacturer_code") or "").strip(),
            str(card.get("code") or "").strip(),
            str(card.get("description") or "").strip(),
            str(card.get("automaker") or "").strip(),
            str(card.get("vehicle") or "").strip(),
            str(card.get("category") or "").strip(),
            str(card.get("brand") or "").strip(),
            "autopeça",
        ]
        return " ".join(part for part in parts if part)[:260]

    def _migrate_assets_dialog(self) -> None:
        msg = QMessageBox(self)
        msg.setWindowTitle("Migrar assets")
        msg.setText("Como deseja migrar as imagens já vinculadas para a Asset Library?")
        manufacturer_button = msg.addButton("Código fabricante", QMessageBox.ButtonRole.AcceptRole)
        internal_button = msg.addButton("Código interno", QMessageBox.ButtonRole.AcceptRole)
        cancel_button = msg.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        msg.exec()
        clicked = msg.clickedButton()
        if clicked == cancel_button:
            return
        if clicked == manufacturer_button:
            save_mode = "manufacturer"
        elif clicked == internal_button:
            save_mode = "internal"
        else:
            return
        self._start_asset_job("migrate", save_mode, "Migrando assets em segundo plano...")

    def _export_images_dialog(self) -> None:
        msg = QMessageBox(self)
        msg.setWindowTitle("Exportar imagens")
        msg.setText("Escolha o padrão de nome para exportar as imagens vinculadas.")
        manufacturer_button = msg.addButton("Código fabricante", QMessageBox.ButtonRole.AcceptRole)
        internal_button = msg.addButton("Código interno", QMessageBox.ButtonRole.AcceptRole)
        cancel_button = msg.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        msg.exec()
        clicked = msg.clickedButton()
        if clicked == cancel_button:
            return
        if clicked == manufacturer_button:
            naming = "manufacturer"
        elif clicked == internal_button:
            naming = "internal"
        else:
            return
        self._start_asset_job("export", naming, "Exportando imagens em segundo plano...")

    def _start_asset_job(self, mode: str, option: str, title: str) -> None:
        self._asset_progress = QProgressDialog(title, "Continuar em segundo plano", 0, 0, self)
        self._asset_progress.setWindowTitle("AXION")
        self._asset_progress.setWindowModality(Qt.WindowModality.NonModal)
        self._asset_progress.setMinimumDuration(0)
        self._asset_progress.show()

        job = _AssetJob(mode=mode, engine=self._engine, cards=self.cards, project_dir=self.project_dir, option=option)
        job.signals.finished.connect(self._on_asset_job_finished)
        job.signals.failed.connect(self._on_asset_job_failed)
        self._asset_job_pool.start(job)

    @Slot(str, dict, str)
    def _on_asset_job_finished(self, mode: str, result: dict, path: str) -> None:
        if self._asset_progress is not None:
            self._asset_progress.close()
            self._asset_progress = None
        self._image_exists_cache.clear()
        self._schedule_refresh()
        if mode == "migrate":
            QMessageBox.information(
                self,
                "Migração concluída",
                (
                    f"Processadas: {result.get('processed', 0)}\\n"
                    f"Salvas por código fabricante: {result.get('saved_manufacturer', 0)}\\n"
                    f"Salvas por código interno: {result.get('saved_internal', 0)}\\n"
                    f"Sem imagem: {result.get('skipped_no_image', 0)}\\n"
                    f"Sem código: {result.get('skipped_no_code', 0)}\\n"
                    f"Erros: {result.get('errors', 0)}"
                ),
            )
            return
        QMessageBox.information(self, "Exportação concluída", f"Imagens exportadas em:\\n\\n{path}")

    @Slot(str)
    def _on_asset_job_failed(self, message: str) -> None:
        if self._asset_progress is not None:
            self._asset_progress.close()
            self._asset_progress = None
        QMessageBox.critical(self, "Operação não concluída", message)

    def _import_image(self, card: dict, preview_label: QLabel | None = None, state_label: QLabel | None = None) -> None:
        source, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar imagem validada",
            "",
            "Imagens (*.jpg *.jpeg *.png *.webp *.jfif *.bmp)",
        )
        if not source:
            return
        self._apply_image_path(Path(source), card, preview_label, state_label)

    def _apply_image_path(
        self,
        source: Path,
        card: dict,
        preview_label: QLabel | None = None,
        state_label: QLabel | None = None,
    ) -> None:
        try:
            destination = self._engine.import_for_card(source, self.project_dir, card)
        except Exception as exc:
            QMessageBox.critical(self, "Imagem não aplicada", str(exc))
            return

        card["visual_status"] = "substituida"
        card["visual_source"] = "manual"

        # V7.0.2: ao trocar imagem do mesmo código, os caminhos oficiais podem continuar
        # parecidos. Limpamos caches para a UI não manter a foto anterior presa no card.
        self._image_exists_cache.clear()
        self._prompt_cache.clear()
        try:
            QPixmapCache.clear()
        except Exception:
            pass

        if preview_label is not None:
            preview_label.clear()
            self._set_preview(preview_label, card)
            preview_label.repaint()
            preview_label.update()
        if state_label is not None:
            state_label.setText(self._status_text(card))
            state_label.repaint()
            state_label.update()

        # Emite apenas para salvar o workspace. O EditorShell V6.2.1 não deve renderizar preview aqui.
        self.image_applied.emit(str(card.get("__uid") or ""), str(destination))

    def _copy_reference_image(self, card: dict, state_label: QLabel | None = None) -> None:
        path = self._reference_image_path(card)
        if not path:
            return
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path))])
        mime.setText(str(path))
        QApplication.clipboard().setMimeData(mime)
        if state_label is not None:
            state_label.setText(self._status_text(card) + " | imagem copiada")

    def _open_image_file(self, card: dict) -> None:
        path = self._reference_image_path(card)
        if not path:
            return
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

    def _open_image_folder(self, card: dict) -> None:
        path = self._reference_image_path(card)
        if not path:
            return
        folder = path.parent
        try:
            if os.name == "nt":
                os.startfile(str(folder))  # type: ignore[attr-defined]
                return
        except Exception:
            pass
        try:
            webbrowser.open(folder.as_uri())
        except Exception:
            return

    def _select_uid(self, uid: str) -> None:
        if not uid:
            return
        self.selected_requested.emit(uid)

    @staticmethod
    def _copy_text(text: str) -> None:
        QApplication.clipboard().setText(str(text or ""))

    @classmethod
    def _detected_side(cls, card: dict) -> str:
        text = cls._normalize_side_text(
            " ".join(
                str(card.get(key) or "")
                for key in ("description", "category", "subtype", "modifiers")
            )
        )
        if re.search(r"\b(DIREITO|DIREITA|DIR|LD|RH|RIGHT)\b", text):
            return "direito"
        if re.search(r"\b(ESQUERDO|ESQUERDA|ESQ|LE|LH|LEFT)\b", text):
            return "esquerdo"
        return ""

    @classmethod
    def _opposite_side(cls, card: dict) -> str:
        side = cls._detected_side(card)
        if side == "direito":
            return "esquerdo"
        if side == "esquerdo":
            return "direito"
        return ""

    @classmethod
    def _is_pair_candidate(cls, card: dict) -> bool:
        text = cls._normalize_side_text(
            " ".join(
                str(card.get(key) or "")
                for key in ("description", "category", "subtype", "modifiers")
            )
        )
        if cls._detected_side(card):
            return True
        return bool(
            re.search(
                r"\b(FAROL|LANTERNA|RETROVISOR|MILHA|PISCA|PARALAMA|PUXADOR|MOLDURA|GRADE|TELA|GUIA|SUPORTE|FRISO)\b",
                text,
            )
        )

    @staticmethod
    def _normalize_side_text(value: str) -> str:
        return (
            str(value or "")
            .upper()
            .replace("Á", "A")
            .replace("À", "A")
            .replace("Â", "A")
            .replace("Ã", "A")
            .replace("É", "E")
            .replace("Ê", "E")
            .replace("Í", "I")
            .replace("Ó", "O")
            .replace("Ô", "O")
            .replace("Õ", "O")
            .replace("Ú", "U")
            .replace("Ç", "C")
        )

    @staticmethod
    def _extract_product_color(description: str) -> str:
        colors = (
            "preto", "branco", "cromado", "cromo", "prata", "cinza", "grafite",
            "vermelho", "azul", "verde", "amarelo", "bege", "marrom",
            "transparente", "fume", "fumê",
        )
        text = str(description or "").lower()
        for color in colors:
            if re.search(rf"\b{re.escape(color)}\b", text):
                return "fume" if color == "fumê" else color
        return ""

    @staticmethod
    def _clear_layout(layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            child_layout = item.layout()
            if widget is not None:
                widget.deleteLater()
            elif child_layout is not None:
                while child_layout.count():
                    child = child_layout.takeAt(0)
                    child_widget = child.widget()
                    if child_widget is not None:
                        child_widget.deleteLater()
