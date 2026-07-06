from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QApplication,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from axion.core.workspace.workspace import Workspace
from axion.services.pdf.composition import (
    ImageStrategy,
    LayoutStrategy,
    LiveCatalogComposer,
    PromptProfile,
)

try:
    from axion.services.pdf.composition import VehicleMediaService
except Exception:  # pragma: no cover - keeps older builds compatible during staged rollout
    VehicleMediaService = None  # type: ignore[assignment]


class CatalogCompositionStudioDialog(QDialog):
    """Live catalog composer for customer-facing PDF composition profiles.

    The user edits a catalog experience (appearance, organization, images and
    AI profile). Internally the dialog only updates a CompositionProfile.
    """

    profile_applied = Signal(str)
    profile_changed = Signal(str)

    def __init__(
        self,
        workspace: Workspace,
        composer: LiveCatalogComposer | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.workspace = workspace
        self.composer = composer or LiveCatalogComposer()
        self.composer.load_from_workspace(workspace)
        self.vehicle_media_service = VehicleMediaService() if VehicleMediaService is not None else None
        self._loading = False

        self.setObjectName("axionDialog")
        self.setWindowTitle("Compositor de Catálogo")
        self.setMinimumSize(980, 680)

        self._build_ui()
        self._load_profile_into_controls()
        self._refresh_preview()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("Compositor de Catálogo")
        title.setObjectName("panelTitle")
        subtitle = QLabel("Monte o catálogo visualmente. O AXION converte suas escolhas em CompositionProfile.")
        subtitle.setObjectName("panelText")
        title_box = QVBoxLayout()
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box, 1)

        self.profile_combo = QComboBox()
        self.profile_combo.setMinimumWidth(280)
        self.profile_combo.currentIndexChanged.connect(self._on_profile_selected)
        header.addWidget(QLabel("Perfil:"))
        header.addWidget(self.profile_combo)

        duplicate_btn = QPushButton("Duplicar")
        duplicate_btn.setObjectName("secondaryButton")
        duplicate_btn.clicked.connect(self._duplicate_profile)
        export_btn = QPushButton("Exportar")
        export_btn.setObjectName("secondaryButton")
        export_btn.clicked.connect(self._export_profile)
        import_btn = QPushButton("Importar")
        import_btn.setObjectName("secondaryButton")
        import_btn.clicked.connect(self._import_profile)
        header.addWidget(duplicate_btn)
        header.addWidget(export_btn)
        header.addWidget(import_btn)
        root.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(14)
        root.addLayout(body, 1)

        config_panel = QFrame()
        config_panel.setObjectName("editorPanel")
        config_layout = QVBoxLayout(config_panel)
        config_layout.setContentsMargins(14, 14, 14, 14)
        config_layout.setSpacing(12)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Nome do perfil")
        self.name_input.editingFinished.connect(self._update_identity)
        config_layout.addWidget(self._section_label("Identidade"))
        config_layout.addWidget(self.name_input)

        self.description_input = QTextEdit()
        self.description_input.setPlaceholderText("Descrição opcional")
        self.description_input.setMaximumHeight(74)
        self.description_input.textChanged.connect(self._update_identity)
        config_layout.addWidget(self.description_input)

        config_layout.addWidget(self._section_label("Aparência"))
        self.appearance_combo = QComboBox()
        self._add_items(
            self.appearance_combo,
            [
                ("axion_premium", "AXION Premium"),
            ],
        )
        self.appearance_combo.currentIndexChanged.connect(self._on_controls_changed)
        config_layout.addWidget(self.appearance_combo)

        config_layout.addWidget(self._section_label("Organização"))
        self.layout_combo = QComboBox()
        self._add_items(
            self.layout_combo,
            [
                (LayoutStrategy.CURRENT_BEHAVIOR.value, "Atual"),
                (LayoutStrategy.CATEGORY_VEHICLE_PRODUCT_GRID.value, "Categoria + veículo + grid"),
                (LayoutStrategy.PRODUCT_GRID.value, "Grid de produtos"),
                (LayoutStrategy.PRODUCT_LIST.value, "Lista de produtos"),
                (LayoutStrategy.CARDS.value, "Cards"),
            ],
        )
        self.layout_combo.currentIndexChanged.connect(self._on_controls_changed)
        config_layout.addWidget(self.layout_combo)

        self.policy_checks: dict[str, QCheckBox] = {}
        for field, label in (
            ("show_category_image", "Categoria: mostrar imagem"),
            ("show_category_description", "Categoria: mostrar descrição"),
            ("show_category_banner", "Categoria: usar banner"),
            ("show_product_image", "Produto: mostrar imagem"),
            ("show_code", "Produto: mostrar código"),
            ("show_brand", "Produto: mostrar marca"),
            ("show_application", "Produto: mostrar aplicação"),
            ("show_price", "Produto: mostrar preço"),
            ("show_vehicle_on_category", "Veículo na categoria"),
            ("show_vehicle_on_product", "Veículo no produto"),
        ):
            check = QCheckBox(label)
            check.stateChanged.connect(self._on_controls_changed)
            self.policy_checks[field] = check
            config_layout.addWidget(check)

        config_layout.addWidget(self._build_brand_media_panel())
        config_layout.addWidget(self._build_vehicle_media_panel())

        config_layout.addWidget(self._section_label("GERAL"))

        config_layout.addWidget(self._section_label("Imagens"))
        self.category_image_combo = QComboBox()
        self._add_items(
            self.category_image_combo,
            [
                (ImageStrategy.CURRENT_BEHAVIOR.value, "Categoria: atual"),
                (ImageStrategy.VEHICLE_ONLY.value, "Categoria: veículo"),
                (ImageStrategy.NONE.value, "Categoria: sem imagem"),
            ],
        )
        self.category_image_combo.currentIndexChanged.connect(self._on_controls_changed)
        config_layout.addWidget(self.category_image_combo)

        self.product_image_combo = QComboBox()
        self._add_items(
            self.product_image_combo,
            [
                (ImageStrategy.CURRENT_BEHAVIOR.value, "Produto: atual"),
                (ImageStrategy.PRODUCT_ONLY.value, "Produto: produto"),
                (ImageStrategy.PRODUCT_WITH_VEHICLE.value, "Produto: produto + veículo"),
                (ImageStrategy.NONE.value, "Produto: sem imagem"),
            ],
        )
        self.product_image_combo.currentIndexChanged.connect(self._on_controls_changed)
        config_layout.addWidget(self.product_image_combo)

        config_layout.addWidget(self._section_label("Prompts externos"))
        self.prompt_combo = QComboBox()
        self._add_items(
            self.prompt_combo,
            [
                (PromptProfile.CURRENT_BEHAVIOR.value, "Atual"),
                (PromptProfile.AUTO_PARTS_CLEAN_CATALOG.value, "Autopeças"),
                (PromptProfile.AGRICULTURAL.value, "Agrícola"),
                (PromptProfile.TRUCKS.value, "Caminhões"),
                (PromptProfile.PREMIUM.value, "Premium"),
                (PromptProfile.CUSTOM.value, "Personalizado"),
            ],
        )
        self.prompt_combo.currentIndexChanged.connect(self._on_controls_changed)
        config_layout.addWidget(self.prompt_combo)
        config_layout.addStretch()

        config_scroll = QScrollArea()
        config_scroll.setObjectName("editorPanel")
        config_scroll.setWidgetResizable(True)
        config_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        config_scroll.setWidget(config_panel)
        config_scroll.setMinimumWidth(300)

        preview_panel = QFrame()
        preview_panel.setObjectName("editorPanel")
        preview_layout = QVBoxLayout(preview_panel)
        preview_layout.setContentsMargins(14, 14, 14, 14)
        preview_layout.setSpacing(10)

        preview_title = QLabel("Preview vivo")
        preview_title.setObjectName("panelTitle")
        preview_layout.addWidget(preview_title)

        self.preview_label = QLabel()
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.preview_label.setWordWrap(True)
        self.preview_label.setObjectName("panelText")
        preview_layout.addWidget(self.preview_label, 1)

        self.status_label = QLabel("")
        self.status_label.setObjectName("panelText")
        preview_layout.addWidget(self.status_label)

        body.addWidget(config_scroll, 0)
        body.addWidget(preview_panel, 1)

        actions = QHBoxLayout()
        actions.addStretch()
        apply_btn = QPushButton("Aplicar agora")
        apply_btn.setObjectName("primaryButton")
        apply_btn.clicked.connect(self._apply_to_workspace)
        close_btn = QPushButton("Fechar")
        close_btn.setObjectName("secondaryButton")
        close_btn.clicked.connect(self.accept)
        actions.addWidget(apply_btn)
        actions.addWidget(close_btn)
        root.addLayout(actions)


    def _build_brand_media_panel(self) -> QFrame:
        panel = self._composer_card("IMAGENS DE MARCA")
        layout = panel.layout()

        title = QLabel("Logos das marcas")
        title.setObjectName("panelText")
        title.setWordWrap(True)
        layout.addWidget(title)

        import_btn = QPushButton("Importar logo")
        import_btn.setObjectName("secondaryButton")
        import_btn.clicked.connect(lambda: self._panel_action("Importação de logo será conectada ao Brand Media Engine."))
        prompt_btn = QPushButton("Copiar prompt marca")
        prompt_btn.setObjectName("secondaryButton")
        prompt_btn.clicked.connect(self._copy_brand_prompt)
        layout.addWidget(prompt_btn)
        layout.addWidget(import_btn)

        hint = QLabel("Use esta área para manter a identidade da marca consistente no Preview e no PDF.")
        hint.setObjectName("panelText")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        return panel

    def _build_vehicle_media_panel(self) -> QFrame:
        panel = self._composer_card("IMAGENS DE VEÍCULOS")
        layout = panel.layout()

        vehicle_title = QLabel("VEÍCULO")
        vehicle_title.setObjectName("panelTitle")
        layout.addWidget(vehicle_title)

        self.vehicle_photo_preview = QLabel("Foto do veículo - Nenhuma imagem selecionada")
        self.vehicle_photo_preview.setObjectName("vehiclePreviewBox")
        self.vehicle_photo_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.vehicle_photo_preview.setWordWrap(True)
        self.vehicle_photo_preview.setMinimumHeight(132)
        self.vehicle_photo_preview.setStyleSheet(
            "QLabel#vehiclePreviewBox {"
            "border: 1px dashed #3b82f6;"
            "border-radius: 14px;"
            "padding: 18px;"
            "background: rgba(59, 130, 246, 0.08);"
            "color: #cbd5e1;"
            "}"
        )
        layout.addWidget(self.vehicle_photo_preview)

        change_btn = QPushButton("Trocar")
        change_btn.setObjectName("secondaryButton")
        change_btn.clicked.connect(self._select_vehicle_photo)
        remove_btn = QPushButton("Remover")
        remove_btn.setObjectName("secondaryButton")
        remove_btn.clicked.connect(self._remove_vehicle_photo_preview)
        layout.addWidget(change_btn)
        layout.addWidget(remove_btn)

        prompt_label = QLabel("Prompt externo")
        prompt_label.setObjectName("panelTitle")
        layout.addWidget(prompt_label)

        self.vehicle_prompt_input = QTextEdit()
        self.vehicle_prompt_input.setMaximumHeight(92)
        self.vehicle_prompt_input.setPlaceholderText(
            "Ex.: Audi A3 2001 hatchback prata, vista 3/4 dianteira, fundo transparente, catálogo automotivo, alta resolução."
        )
        self.vehicle_prompt_input.setPlainText(
            "Veículo em vista 3/4 dianteira, fundo transparente, iluminação de estúdio, catálogo automotivo, alta resolução."
        )
        layout.addWidget(self.vehicle_prompt_input)

        prompt_row = QHBoxLayout()
        copy_prompt_btn = QPushButton("Copiar Prompt")
        copy_prompt_btn.setObjectName("secondaryButton")
        copy_prompt_btn.clicked.connect(self._copy_vehicle_prompt)
        edit_prompt_btn = QPushButton("Editar")
        edit_prompt_btn.setObjectName("secondaryButton")
        edit_prompt_btn.clicked.connect(lambda: self.vehicle_prompt_input.setFocus())
        prompt_row.addWidget(copy_prompt_btn)
        prompt_row.addWidget(edit_prompt_btn)
        layout.addLayout(prompt_row)

        origin_label = QLabel("Origem")
        origin_label.setObjectName("panelTitle")
        layout.addWidget(origin_label)

        self.vehicle_origin_combo = QComboBox()
        self._add_items(
            self.vehicle_origin_combo,
            [
                ("manual", "Manual"),
                ("library", "Biblioteca"),
            ],
        )
        layout.addWidget(self.vehicle_origin_combo)

        self.use_vehicle_photo_check = QCheckBox("Usar foto do veículo no cabeçalho")
        self.use_vehicle_photo_check.setChecked(True)
        self.use_vehicle_photo_check.stateChanged.connect(self._on_controls_changed)
        layout.addWidget(self.use_vehicle_photo_check)

        apply_btn = QPushButton("Aplicar")
        apply_btn.setObjectName("primaryButton")
        apply_btn.clicked.connect(self._apply_to_workspace)
        layout.addWidget(apply_btn)

        hint = QLabel("Copie o prompt, gere externamente, importe a imagem validada e aplique ao catálogo.")
        hint.setObjectName("panelText")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        return panel

    def _composer_card(self, title: str) -> QFrame:
        panel = QFrame()
        panel.setObjectName("editorPanel")
        panel.setStyleSheet(
            "QFrame#editorPanel {"
            "border: 1px solid rgba(148, 163, 184, 0.22);"
            "border-radius: 16px;"
            "background: rgba(15, 23, 42, 0.50);"
            "}"
        )
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(9)
        header = QLabel(title)
        header.setObjectName("panelTitle")
        layout.addWidget(header)
        return panel

    def _selected_vehicle_context(self) -> tuple[str, str]:
        """Return the active vehicle context used by the side composer.

        The editor can open the composer without a selected tree node, so this
        method resolves the most useful fallback from workspace settings and
        catalog cards. Keeping this here avoids coupling the dialog to the
        LibraryTree implementation.
        """

        settings = getattr(self.workspace, "settings", {}) or {}
        for maker_key, vehicle_key in (
            ("selected_automaker", "selected_vehicle"),
            ("current_automaker", "current_vehicle"),
            ("active_automaker", "active_vehicle"),
            ("catalog_automaker", "catalog_vehicle"),
        ):
            automaker = str(settings.get(maker_key) or "").strip()
            vehicle = str(settings.get(vehicle_key) or "").strip()
            if automaker and vehicle:
                return automaker, vehicle

        for page in getattr(self.workspace, "pages", []) or []:
            for card in page.get("cards", []) or []:
                automaker = str(
                    card.get("automaker")
                    or card.get("montadora")
                    or card.get("brand")
                    or card.get("marca")
                    or ""
                ).strip()
                vehicle = str(
                    card.get("vehicle")
                    or card.get("veiculo")
                    or card.get("model")
                    or card.get("modelo")
                    or card.get("application")
                    or card.get("aplicacao")
                    or ""
                ).strip()
                if automaker and vehicle:
                    return automaker, vehicle

        return "", ""

    def _selected_brand_context(self) -> str:
        automaker, _vehicle = self._selected_vehicle_context()
        if automaker:
            return automaker
        settings = getattr(self.workspace, "settings", {}) or {}
        for key in ("selected_brand", "current_brand", "active_brand", "catalog_brand"):
            brand = str(settings.get(key) or "").strip()
            if brand:
                return brand
        for page in getattr(self.workspace, "pages", []) or []:
            for card in page.get("cards", []) or []:
                brand = str(card.get("brand") or card.get("marca") or card.get("automaker") or "").strip()
                if brand:
                    return brand
        return ""

    def _load_vehicle_media_into_controls(self) -> None:
        automaker, vehicle = self._selected_vehicle_context()
        if not automaker or not vehicle:
            self.vehicle_photo_preview.setPixmap(QPixmap())
            self.vehicle_photo_preview.setText("Foto do veículo - Selecione um veículo no catálogo")
            if hasattr(self, "vehicle_prompt_input"):
                self.vehicle_prompt_input.setPlainText("")
            return

        if self.vehicle_media_service is None:
            self.vehicle_photo_preview.setText(f"{automaker} {vehicle} - VehicleMediaService indisponível")
            return

        try:
            asset = self.vehicle_media_service.repository.get_vehicle(automaker, vehicle)
            prompt = self.vehicle_media_service.prompt_for_vehicle(automaker, vehicle)
        except Exception as exc:
            self.vehicle_photo_preview.setText(f"{automaker} {vehicle} - Erro ao carregar mídia: {exc}")
            return

        if hasattr(self, "vehicle_prompt_input") and prompt:
            previous = self.vehicle_prompt_input.blockSignals(True)
            self.vehicle_prompt_input.setPlainText(prompt)
            self.vehicle_prompt_input.blockSignals(previous)

        image_path = str(getattr(asset, "image_path", "") or getattr(asset, "thumb_path", "") or "").strip()
        self._set_vehicle_preview_image(image_path, automaker, vehicle)

    def _set_vehicle_preview_image(self, image_path: str, automaker: str = "", vehicle: str = "") -> None:
        path = Path(image_path) if image_path else None
        if path and path.is_file():
            pixmap = QPixmap(str(path))
            if not pixmap.isNull():
                self.vehicle_photo_preview.setPixmap(
                    pixmap.scaled(
                        420,
                        210,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
                self.vehicle_photo_preview.setText("")
                return
        label = f"{automaker} {vehicle}".strip()
        self.vehicle_photo_preview.setPixmap(QPixmap())
        self.vehicle_photo_preview.setText(f"Foto do veículo - {label or 'Nenhum veículo'} - Nenhuma imagem selecionada")

    def _sync_vehicle_media_runtime(self, message: str) -> None:
        if self.vehicle_media_service is not None:
            settings = self.vehicle_media_service.apply_to_workspace(self.workspace)
            if hasattr(self.composer, "apply_runtime_media"):
                try:
                    self.composer.apply_runtime_media(settings)
                except Exception:
                    pass
        self._auto_apply_profile()
        self._refresh_preview()
        self._panel_action(message)

    def _select_vehicle_photo(self) -> None:
        automaker, vehicle = self._selected_vehicle_context()
        if not automaker or not vehicle:
            QMessageBox.warning(self, "Veículo não selecionado", "Selecione um veículo antes de inserir a foto.")
            return
        if self.vehicle_media_service is None:
            QMessageBox.warning(self, "Vehicle Media Engine", "VehicleMediaService não está disponível neste build.")
            return

        path, _ = QFileDialog.getOpenFileName(
            self,
            f"Selecionar foto do veículo · {automaker} {vehicle}",
            "",
            "Imagens (*.png *.jpg *.jpeg *.webp *.bmp)",
        )
        if not path:
            return

        try:
            asset = self.vehicle_media_service.import_vehicle_image(automaker, vehicle, Path(path))
            prompt = self.vehicle_prompt_input.toPlainText().strip()
            if prompt:
                self.vehicle_media_service.set_vehicle_prompt(automaker, vehicle, prompt)
            self._set_vehicle_preview_image(asset.thumb_path or asset.image_path, automaker, vehicle)
            self._sync_vehicle_media_runtime(f"✓ Foto do veículo aplicada: {automaker} {vehicle}")
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao inserir foto", str(exc))

    def _remove_vehicle_photo_preview(self) -> None:
        automaker, vehicle = self._selected_vehicle_context()
        if not automaker or not vehicle:
            QMessageBox.warning(self, "Veículo não selecionado", "Selecione um veículo antes de remover a foto.")
            return
        if self.vehicle_media_service is None:
            self.vehicle_photo_preview.setText("Foto do veículo - Nenhuma imagem selecionada")
            self._panel_action("VehicleMediaService indisponível. Remoção feita apenas na UI.")
            return

        try:
            self.vehicle_media_service.remove_vehicle_image(automaker, vehicle)
            self._set_vehicle_preview_image("", automaker, vehicle)
            self._sync_vehicle_media_runtime(f"✓ Foto do veículo removida: {automaker} {vehicle}")
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao remover foto", str(exc))

    def _generate_vehicle_image(self) -> None:
        self._copy_vehicle_prompt()
        self._panel_action("Geração interna desativada. Use o prompt em uma IA externa e importe a imagem.")

    def _copy_vehicle_prompt(self) -> None:
        automaker, vehicle = self._selected_vehicle_context()
        prompt = self.vehicle_prompt_input.toPlainText().strip()
        if self.vehicle_media_service is not None and automaker and vehicle:
            if prompt:
                try:
                    self.vehicle_media_service.set_vehicle_prompt(automaker, vehicle, prompt)
                    self.vehicle_media_service.apply_to_workspace(self.workspace)
                except Exception:
                    pass
            else:
                try:
                    prompt = self.vehicle_media_service.prompt_for_vehicle(automaker, vehicle)
                    self.vehicle_prompt_input.setPlainText(prompt)
                except Exception:
                    pass
        QApplication.clipboard().setText(prompt)
        self._panel_action("Prompt do veículo copiado.")

    def _copy_brand_prompt(self) -> None:
        brand = self._selected_brand_context()
        prompt = "Logotipo oficial da marca automotiva, fundo transparente, alta resolução, uso em catálogo profissional."
        if self.vehicle_media_service is not None and brand:
            try:
                prompt = self.vehicle_media_service.prompt_for_brand_logo(brand)
                self.vehicle_media_service.set_brand_prompt(brand, prompt)
                self.vehicle_media_service.apply_to_workspace(self.workspace)
            except Exception:
                pass
        QApplication.clipboard().setText(prompt)
        self._panel_action("Prompt de marca copiado.")

    def _panel_action(self, message: str) -> None:
        if hasattr(self, "status_label"):
            self.status_label.setText(message)

    def _reload_profile_combo(self) -> None:
        current = self.composer.active_profile.id
        self._loading = True
        self.profile_combo.clear()
        for profile in self.composer.list_profiles():
            self.profile_combo.addItem(profile.name, profile.id)
        index = self.profile_combo.findData(current)
        if index >= 0:
            self.profile_combo.setCurrentIndex(index)
        self._loading = False

    def _load_profile_into_controls(self) -> None:
        self._reload_profile_combo()
        profile = self.composer.active_profile
        self._loading = True
        self.name_input.setText(profile.name)
        self.description_input.setPlainText(profile.description)
        self._set_combo_value(self.appearance_combo, profile.appearance_profile if profile.appearance_profile not in {"current_behavior", "editorial", "luxury", "dark", "minimal"} else "axion_premium")
        self._set_combo_value(self.layout_combo, profile.layout_strategy.value)
        self._set_combo_value(self.category_image_combo, profile.category_image_strategy.value)
        self._set_combo_value(self.product_image_combo, profile.product_image_strategy.value)
        self._set_combo_value(self.prompt_combo, profile.prompt_profile.value)
        for field, check in self.policy_checks.items():
            check.setChecked(profile.policy.resolve(field))
        self._loading = False
        self._load_vehicle_media_into_controls()

    def _on_profile_selected(self) -> None:
        if self._loading:
            return
        profile_id = str(self.profile_combo.currentData() or "")
        self.composer.select_profile(profile_id)
        self.composer.apply_to_workspace(self.workspace)
        self.profile_changed.emit(self.composer.active_profile.id)
        self._load_profile_into_controls()
        self._refresh_preview()

    def _update_identity(self) -> None:
        if self._loading:
            return
        self.composer.update_identity(
            name=self.name_input.text(),
            description=self.description_input.toPlainText(),
        )
        self._reload_profile_combo()
        self._auto_apply_profile()
        self._refresh_preview()

    def _on_controls_changed(self) -> None:
        if self._loading:
            return
        self.composer.update_appearance(str(self.appearance_combo.currentData() or "axion_premium"))
        self.composer.update_layout(str(self.layout_combo.currentData() or LayoutStrategy.CURRENT_BEHAVIOR.value))
        self.composer.update_category_image(str(self.category_image_combo.currentData() or ImageStrategy.CURRENT_BEHAVIOR.value))
        self.composer.update_product_image(str(self.product_image_combo.currentData() or ImageStrategy.CURRENT_BEHAVIOR.value))
        self.composer.update_prompt_profile(str(self.prompt_combo.currentData() or PromptProfile.CURRENT_BEHAVIOR.value))
        self.composer.update_policy(
            **{field: check.isChecked() for field, check in self.policy_checks.items()}
        )
        self._auto_apply_profile()
        self._refresh_preview()

    def _refresh_preview(self) -> None:
        summary = self.composer.preview_summary(self.workspace)
        fields = "\n".join(f"• {field}" for field in summary["visible_fields"]) or "• Nenhum campo adicional"
        self.preview_label.setText(
            f"<b>{summary['name']}</b><br><br>"
            f"<b>Aparência:</b> {summary['appearance']}<br>"
            f"<b>Layout:</b> {summary['layout']}<br>"
            f"<b>Imagem da categoria:</b> {summary['category_image']}<br>"
            f"<b>Imagem do produto:</b> {summary['product_image']}<br>"
            f"<b>IA:</b> {summary['prompt_profile']}<br><br>"
            f"<b>Projeto atual:</b> {summary['page_count']} páginas / {summary['product_count']} produtos<br><br>"
            f"<b>Campos visíveis:</b><br>{fields.replace(chr(10), '<br>')}"
        )
        self.status_label.setText(
            f"✓ Aplicado automaticamente ao projeto · Perfil salvo em DATA/pdf/composition/{summary['profile_id']}.json"
        )

    def _auto_apply_profile(self) -> None:
        self.composer.apply_to_workspace(self.workspace)
        self.profile_changed.emit(self.composer.active_profile.id)

    def _apply_to_workspace(self) -> None:
        if self.vehicle_media_service is not None:
            automaker, vehicle = self._selected_vehicle_context()
            prompt = self.vehicle_prompt_input.toPlainText().strip() if hasattr(self, "vehicle_prompt_input") else ""
            try:
                if automaker and vehicle and prompt:
                    self.vehicle_media_service.set_vehicle_prompt(automaker, vehicle, prompt)
                self.vehicle_media_service.apply_to_workspace(self.workspace)
            except Exception:
                pass
        self.composer.apply_to_workspace(self.workspace)
        self.profile_applied.emit(self.composer.active_profile.id)
        self.profile_changed.emit(self.composer.active_profile.id)
        self.status_label.setText(f"✓ Perfil aplicado ao projeto: {self.composer.active_profile.name}")

    def _duplicate_profile(self) -> None:
        duplicate = self.composer.duplicate_active()
        self.composer.select_profile(duplicate.id)
        self._auto_apply_profile()
        self._load_profile_into_controls()
        self._refresh_preview()

    def _export_profile(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar perfil de composição",
            f"{self.composer.active_profile.id}.json",
            "AXION Composition Profile (*.json)",
        )
        if not path:
            return
        self.composer.repository.export_profile(self.composer.active_profile.id, Path(path))
        self.status_label.setText(f"Perfil exportado: {path}")

    def _import_profile(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Importar perfil de composição",
            "",
            "AXION Composition Profile (*.json)",
        )
        if not path:
            return
        try:
            profile = self.composer.repository.import_profile(Path(path))
        except Exception as exc:
            QMessageBox.warning(self, "Importar perfil", f"Não foi possível importar o perfil:\n{exc}")
            return
        self.composer.select_profile(profile.id)
        self._auto_apply_profile()
        self._load_profile_into_controls()
        self._refresh_preview()

    @staticmethod
    def _section_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("panelTitle")
        return label

    @staticmethod
    def _add_items(combo: QComboBox, rows: list[tuple[str, str]]) -> None:
        for value, label in rows:
            combo.addItem(label, value)

    @staticmethod
    def _set_combo_value(combo: QComboBox, value: str) -> None:
        index = combo.findData(value)
        if index < 0:
            index = combo.findData(str(value or ""))
        combo.setCurrentIndex(index if index >= 0 else 0)
