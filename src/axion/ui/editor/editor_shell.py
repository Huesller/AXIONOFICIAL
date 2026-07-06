from __future__ import annotations

from pathlib import Path
from dataclasses import dataclass
from collections import defaultdict
import json
import re
import csv
import html
import shutil
from urllib.parse import quote_plus


from PySide6.QtCore import Signal, Qt, QTimer, QMimeData, QObject, QRunnable, QThreadPool, Slot, QRectF, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QPixmap, QColor, QDrag, QPainter, QPen, QBrush
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSlider,
    QSizePolicy,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QFileDialog,
    QColorDialog,
    QMenu,
    QMessageBox,
    QWidget,
    QDialog,
    QDialogButtonBox,
    QApplication,
    QTextEdit,
    QInputDialog,
    QGridLayout,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
)

from axion.engines.asset_engine import ImageEngine
from axion.services.ai_visual.prompt_builder import AiVisualPromptBuilder
from axion.core.workspace.workspace import Workspace
from axion.core.workspace.workspace_engine import WorkspaceEngine
from axion.engines.theme_engine.design.registry import DESIGN_REGISTRY
from axion.engines.render_engine.pdf.builders.catalog_pdf_builder import CatalogPdfBuilder
from axion.engines.render_engine.pdf.engine.pdf_document import PageKind
from axion.services.pdf.preview_service import PreviewService
from axion.ui.editor.missing_image_recovery_dialog import MissingImageRecoveryDialog
from axion.ui.editor.visual_editor_dialog import VisualEditorDialog
from axion.services.pdf.composition import (
    ImageStrategy,
    LayoutStrategy,
    LiveCatalogComposer,
    PromptProfile,
)
from axion.services.ai_visual import AiVisualService


class NoWheelComboBox(QComboBox):
    """Combo sem alteração acidental pelo scroll do mouse.

    O scroll da roda fica reservado para a página/painel; o valor só muda
    quando o usuário abre o combo e escolhe uma opção.
    """
    def wheelEvent(self, event):
        event.ignore()


RIGHT_PANEL_WIDTH = 420
RIGHT_PANEL_CONTENT_WIDTH = 378


@dataclass(frozen=True)
class PreviewHitRegion:
    key: str
    kind: str
    rect: QRectF
    label: str
    payload: dict
    priority: int = 0


class InteractivePreviewLabel(QLabel):
    region_clicked = Signal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._regions: list[PreviewHitRegion] = []
        self._hover_key = ""
        self._selected_key = ""
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.ArrowCursor)

    def set_regions(self, regions: list[PreviewHitRegion]) -> None:
        self._regions = sorted(regions, key=lambda item: item.priority, reverse=True)
        if self._hover_key and not any(item.key == self._hover_key for item in self._regions):
            self._hover_key = ""
        self.update()

    def set_selected_key(self, key: str) -> None:
        next_key = str(key or "")
        if next_key == self._selected_key:
            return
        self._selected_key = next_key
        self.update()

    def leaveEvent(self, event) -> None:
        self._hover_key = ""
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update()
        super().leaveEvent(event)

    def mouseMoveEvent(self, event) -> None:
        region = self._region_at(event.position())
        next_key = region.key if region else ""
        if next_key != self._hover_key:
            self._hover_key = next_key
            self.setCursor(Qt.CursorShape.PointingHandCursor if region else Qt.CursorShape.ArrowCursor)
            self.update()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            region = self._region_at(event.position())
            if region:
                self.region_clicked.emit(region)
                return
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if not self._regions:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        accent = QColor("#0A84FF")
        for region in self._regions:
            is_hover = region.key == self._hover_key
            is_selected = region.key == self._selected_key
            if not is_hover and not is_selected:
                continue
            rect = region.rect.adjusted(1.0, 1.0, -1.0, -1.0)
            pen = QPen(accent)
            pen.setWidth(3 if is_selected else 2)
            painter.setPen(pen)
            fill = QColor(10, 132, 255, 38 if is_selected else 24)
            painter.setBrush(QBrush(fill))
            painter.drawRoundedRect(rect, 9, 9)
            if is_hover and region.label:
                self._draw_label(painter, rect, region.label)
        painter.end()

    def _draw_label(self, painter: QPainter, rect: QRectF, text: str) -> None:
        label = str(text or "").strip()
        if not label:
            return
        font = painter.font()
        font.setPointSize(max(8, min(10, font.pointSize() or 9)))
        font.setBold(True)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        width = min(max(72, metrics.horizontalAdvance(label) + 18), int(rect.width()))
        label_rect = QRectF(rect.left() + 8, max(6.0, rect.top() + 8), width, 24)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(2, 6, 23, 218))
        painter.drawRoundedRect(label_rect, 7, 7)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, label)

    def _region_at(self, point) -> PreviewHitRegion | None:
        for region in self._regions:
            if region.rect.contains(point):
                return region
        return None


class ComposerImageDropLabel(QLabel):
    image_dropped = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event) -> None:
        if self._first_image_path(event.mimeData()):
            event.acceptProposedAction()
            return
        event.ignore()

    def dragMoveEvent(self, event) -> None:
        if self._first_image_path(event.mimeData()):
            event.acceptProposedAction()
            return
        event.ignore()

    def dropEvent(self, event) -> None:
        image_path = self._first_image_path(event.mimeData())
        if not image_path:
            event.ignore()
            return
        self.image_dropped.emit(image_path)
        event.acceptProposedAction()

    @staticmethod
    def _first_image_path(mime_data) -> str:
        for url in mime_data.urls():
            if not url.isLocalFile():
                continue
            path = Path(url.toLocalFile())
            if path.is_file() and path.suffix.lower() in ImageEngine.EXTENSIONS:
                return str(path)
        return ""




class _AiVisualSignals(QObject):
    ready = Signal(str, str)
    failed = Signal(str)


class _AiVisualTask(QRunnable):
    def __init__(self, card: dict, project_dir: Path, reference_image: Path | None = None) -> None:
        super().__init__()
        self.card = card
        self.project_dir = project_dir
        self.reference_image = reference_image
        self.signals = _AiVisualSignals()

    @Slot()
    def run(self) -> None:
        try:
            result = AiVisualService().generate_for_card(
                card=self.card,
                project_dir=self.project_dir,
                reference_image=self.reference_image,
            )
            self.signals.ready.emit(str(result.output_path), result.prompt)
        except Exception as exc:
            self.signals.failed.emit(str(exc))


class LibraryTree(QTreeWidget):
    card_dropped_on_group = Signal(str, str, str, str)
    library_item_dropped = Signal(str, str, str, str, str, str, str, str)
    MIME_TYPE = "application/x-axion-library-item"

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setDragEnabled(True)
        self.setDragDropMode(QTreeWidget.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.viewport().setAcceptDrops(True)
        self.setDropIndicatorShown(True)

    def dragEnterEvent(self, event):
        if self._supported_mime(event.mimeData()):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        item = self.itemAt(event.position().toPoint())
        if (item is not None) and self._supported_mime(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        item = self.itemAt(event.position().toPoint())
        target = item.data(0, Qt.ItemDataRole.UserRole + 1) if item else None
        if not item or not target:
            event.ignore()
            return
        automaker, vehicle, category = target or ("", "", "")
        payload = self._payload_from_mime(event.mimeData())
        if payload:
            self.library_item_dropped.emit(
                str(payload.get("kind") or ""),
                str(payload.get("uid") or ""),
                str(payload.get("automaker") or ""),
                str(payload.get("vehicle") or ""),
                str(payload.get("category") or ""),
                automaker or "",
                vehicle or "",
                category or "",
            )
            event.acceptProposedAction()
        else:
            uid = event.mimeData().text()
            if not uid:
                event.ignore()
                return
            self.card_dropped_on_group.emit(uid, automaker, vehicle, category)
            event.acceptProposedAction()

    def startDrag(self, supported_actions) -> None:
        item = self.currentItem()
        if not item:
            return
        uid = item.data(0, Qt.ItemDataRole.UserRole)
        group = item.data(0, Qt.ItemDataRole.UserRole + 1)
        if not uid and not group:
            return
        automaker, vehicle, category = group or ("", "", "")
        if uid:
            kind = "product"
        elif category:
            kind = "category"
        elif vehicle:
            kind = "vehicle"
        elif automaker:
            kind = "automaker"
        else:
            return
        payload = {
            "kind": kind,
            "uid": str(uid or ""),
            "automaker": automaker or "",
            "vehicle": vehicle or "",
            "category": category or "",
        }
        mime = QMimeData()
        encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        mime.setData(self.MIME_TYPE, encoded)
        if uid:
            mime.setText(str(uid))
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.DropAction.MoveAction)

    def _supported_mime(self, mime_data) -> bool:
        return (
            mime_data.hasFormat(self.MIME_TYPE)
            or mime_data.hasFormat("application/x-axion-card")
            or bool(mime_data.text())
        )

    def _payload_from_mime(self, mime_data) -> dict:
        if not mime_data.hasFormat(self.MIME_TYPE):
            return {}
        try:
            raw = bytes(mime_data.data(self.MIME_TYPE)).decode("utf-8")
            value = json.loads(raw)
            return value if isinstance(value, dict) else {}
        except (TypeError, ValueError, json.JSONDecodeError):
            return {}


class EditorShell(QWidget):
    back_to_dashboard_requested = Signal()
    workspace_changed = Signal()
    export_pdf_requested = Signal()
    import_requested = Signal()
    import_images_requested = Signal()
    diagnostics_requested = Signal()
    observation_requested = Signal()

    def __init__(self, workspace: Workspace, project_path: Path) -> None:
        super().__init__()
        self.workspace = workspace
        self.project_path = project_path
        self._image_engine = ImageEngine()
        self.setAcceptDrops(True)
        self.setObjectName("editorRoot")
        self._selected_uid: str | None = None
        self._ensure_card_ids()
        self._all_cards = self._collect_cards()
        self.workspace.settings.setdefault("preview_columns", 4)
        self.workspace.settings.setdefault("catalog_card_density", "comfortable")
        self.workspace.settings.setdefault("merge_left_right", True)
        ascii_catalog_group = str(self.workspace.settings.get("catalog_group") or "")
        if ascii_catalog_group == "Montadora -> Veiculo -> Categoria":
            self.workspace.settings["catalog_group"] = "Montadora → Veículo → Categoria"
        elif ascii_catalog_group == "Montadora -> Veiculo -> Ano -> Categoria":
            self.workspace.settings["catalog_group"] = "Montadora → Veículo → Ano → Categoria"
        self.workspace.settings.setdefault("catalog_sort", "Alfabética")
        self.workspace.settings.setdefault("catalog_group", "Montadora → Veículo → Categoria")
        if self.workspace.settings.get("catalog_group") not in {"Montadora → Veículo → Categoria", "Montadora → Veículo → Ano → Categoria"}:
            self.workspace.settings["catalog_group"] = "Montadora → Veículo → Categoria"
        project_client = self.workspace.project.client_name or self.workspace.project.name or "Cliente"
        self.workspace.settings.setdefault("pdf_header_left", project_client)
        self.workspace.settings.setdefault("pdf_header_center", "")
        self.workspace.settings.setdefault("pdf_header_right", "{year}")
        self.workspace.settings.setdefault("pdf_footer_left", "")
        self.workspace.settings.setdefault("pdf_footer_center", "")
        self.workspace.settings.setdefault("pdf_footer_right", "{page} / {total_pages}")
        self.workspace.settings.setdefault("pdf_header_brand", project_client)
        self.workspace.settings.pop("preview_pdf_real", None)
        self.workspace.settings.setdefault("client_name", project_client)
        simple_catalog_fields_exist = any(
            key in self.workspace.settings
            for key in (
                "catalog_company_name",
                "catalog_name",
                "catalog_phone",
                "catalog_whatsapp",
                "catalog_site",
                "catalog_additional_info",
            )
        )
        self.workspace.settings.setdefault("catalog_company_name", self.workspace.settings.get("client_name") or project_client)
        self.workspace.settings.setdefault("catalog_name", self.workspace.settings.get("cover_title") or self.workspace.project.name or "")
        self.workspace.settings.setdefault("catalog_phone", "")
        self.workspace.settings.setdefault("catalog_whatsapp", "")
        self.workspace.settings.setdefault("catalog_site", "")
        self.workspace.settings.setdefault("catalog_additional_info", "")
        self.workspace.settings["client_theme"] = DESIGN_REGISTRY.get_client_theme(
            self.workspace.settings.get("client_theme") or DESIGN_REGISTRY.DEFAULT_CLIENT_THEME
        ).name
        default_client_theme = DESIGN_REGISTRY.get_client_theme(
            self.workspace.settings.get("client_theme")
        )
        self.workspace.settings["pdf_theme"] = DESIGN_REGISTRY.resolve_pdf_theme_name(
            self.workspace.settings.get("pdf_theme")
        )
        self.workspace.settings.setdefault("pdf_include_cover", True)
        self.workspace.settings.setdefault("pdf_include_index", True)
        self.workspace.settings.setdefault("pdf_include_institutional", False)
        self.workspace.settings.setdefault("pdf_show_client_logo", True)
        self.workspace.settings.setdefault("pdf_show_manufacturer_code", True)
        self.workspace.settings.setdefault("cover_title", self.workspace.project.name or project_client)
        self.workspace.settings.setdefault("cover_subtitle", "CATALOGO COMERCIAL")
        self.workspace.settings.setdefault("cover_support_text", "Catalogo comercial organizado a partir dos dados do projeto.")
        self.workspace.settings.setdefault("cover_year", "")
        self.workspace.settings.setdefault("cover_highlight_1", "Organizacao clara")
        self.workspace.settings.setdefault("cover_highlight_2", "Consulta objetiva")
        self.workspace.settings.setdefault("cover_highlight_3", "Apresentacao premium")
        self.workspace.settings.setdefault("cover_indicator_products", "")
        self.workspace.settings.setdefault("cover_indicator_categories", "")
        self.workspace.settings.setdefault("cover_indicator_brands", "")
        self.workspace.settings.setdefault("cover_indicator_lines", "")
        self.workspace.settings.setdefault("cover_indicator_year", "")
        self.workspace.settings.setdefault("institutional_text", "")
        self.workspace.settings.setdefault("institutional_contact", "")
        self._sync_catalog_simple_settings(overwrite_headers=simple_catalog_fields_exist)
        self.workspace.settings.setdefault("client_primary_color", default_client_theme.primary)
        self.workspace.settings.setdefault("client_secondary_color", default_client_theme.secondary)
        self.workspace.settings.setdefault("client_logo_path", "")
        self.workspace.settings.setdefault("vehicle_images", {})
        self.workspace.settings.setdefault("brand_logos", {})
        self.workspace.settings.setdefault("vehicle_prompts", {})
        self.workspace.settings.setdefault("brand_logo_prompts", {})
        self.workspace.settings.setdefault("client_header_text", default_client_theme.header_text)
        self.workspace.settings.setdefault("client_footer_text", default_client_theme.footer_text)
        self.workspace.settings.setdefault("ui_library_collapsed", False)
        self.workspace.settings.setdefault("ui_inspector_collapsed", False)
        self.active_right_panel = self._initial_right_panel()
        self.workspace.settings["active_right_panel"] = self.active_right_panel
        self.workspace.settings["ui_inspector_collapsed"] = self.active_right_panel != "inspector"
        self._active_filter_group: tuple[str, str, str] | None = None
        self._preview_page_index = max(
            0,
            int(self.workspace.settings.get("preview_page_index", 0) or 0),
        )
        self._preview_total_pages = 1
        self._preview_zoom_percent = max(
            50,
            min(200, int(self.workspace.settings.get("preview_zoom_percent", 100) or 100)),
        )
        self._preview_source_pixmap = QPixmap()
        self.preview_image_label: InteractivePreviewLabel | None = None
        self._preview_service = PreviewService(self)
        self._preview_service.preview_ready.connect(self._on_preview_ready)
        self._preview_service.preview_failed.connect(self._on_preview_failed)
        self._workspace_engine = WorkspaceEngine()
        self._catalog_composer = LiveCatalogComposer()
        self._catalog_composer.load_from_workspace(self.workspace)
        self._composer_loading = False
        self._ai_visual_pool = QThreadPool.globalInstance()
        self._pending_tree_query = ""
        self._tree_filter_timer = QTimer(self)
        self._tree_filter_timer.setSingleShot(True)
        self._tree_filter_timer.setInterval(250)
        self._tree_filter_timer.timeout.connect(lambda: self._populate_tree(self._pending_tree_query))
        self._structure_refresh_timer = QTimer(self)
        self._structure_refresh_timer.setSingleShot(True)
        self._structure_refresh_timer.setInterval(650)
        self._structure_refresh_timer.timeout.connect(self._apply_deferred_structure_refresh)
        self._preview_render_timer = QTimer(self)
        self._preview_render_timer.setSingleShot(True)
        self._preview_render_timer.setInterval(500)
        self._preview_render_timer.timeout.connect(self._render_canvas)
        self._ux_animations: list[QPropertyAnimation] = []
        self._build_ui()

    def _ensure_card_ids(self) -> None:
        counter = 1
        for page_index, page in enumerate(self.workspace.pages):
            for card_index, card in enumerate(page.get("cards", [])):
                if not card.get("__uid"):
                    code = str(card.get("code") or "SC").replace(" ", "")
                    card["__uid"] = f"p{page_index+1}_{card_index+1}_{code}_{counter}"
                counter += 1

    def _collect_cards(self) -> list[dict]:
        cards: list[dict] = []
        seen: set[str] = set()
        for page in self.workspace.pages:
            for card in page.get("cards", []):
                uid = str(card.get("__uid", ""))
                if uid in seen:
                    continue
                seen.add(uid)
                cards.append(card)
        return cards

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._top_bar())
        self.body_layout = QHBoxLayout()
        self.body_layout.setContentsMargins(12, 8, 12, 10)
        self.body_layout.setSpacing(10)
        self.library_panel = self._library_panel()
        self.canvas_panel = self._canvas_panel()
        self.inspector_panel = self._inspector_panel()
        self.composer_panel = self._composer_panel()
        self.body_layout.addWidget(self.library_panel, 0)
        self.body_layout.addWidget(self.canvas_panel, 1)
        self.body_layout.addWidget(self.inspector_panel, 0)
        self.body_layout.addWidget(self.composer_panel, 0)
        root.addLayout(self.body_layout, stretch=1)
        self._apply_panel_visibility(animate=False)

    def _top_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("editorTopBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(12, 9, 12, 9)
        layout.setSpacing(8)

        brand_box = QFrame()
        brand_box.setObjectName("editorBrandBlock")
        brand_layout = QHBoxLayout(brand_box)
        brand_layout.setContentsMargins(0, 0, 0, 0)
        brand_layout.setSpacing(0)
        brand_mark = QLabel("▰")
        brand_mark.setObjectName("editorBrandMark")
        brand = QLabel("AXION")
        brand.setObjectName("editorBrand")
        brand_layout.addWidget(self._brand_logo_label())
        layout.addWidget(brand_box, 0)

        project_box = self._top_group("PROJETO")
        project_box.setMinimumWidth(250)
        project_layout = self._top_group_row(project_box)
        back_btn = QPushButton("Dashboard")
        back_btn.setObjectName("topNavButton")
        back_btn.setMinimumWidth(98)
        back_btn.clicked.connect(self.back_to_dashboard_requested.emit)
        title = QLabel(self.workspace.project.name or "Novo Projeto")
        title.setObjectName("editorProjectTitle")
        status = QLabel(f"{self.workspace.settings.get('total_products', len(self._all_cards))} produtos • {self.workspace.settings.get('total_pages', len(self.workspace.pages))} páginas")
        status.setObjectName("editorProjectClient")
        project_text = QVBoxLayout()
        project_text.setContentsMargins(0, 0, 0, 0)
        project_text.setSpacing(0)
        project_text.addWidget(title)
        project_text.addWidget(status)
        project_layout.addWidget(back_btn, 0)
        project_layout.addLayout(project_text)
        layout.addWidget(project_box, 1)

        editor_box = self._top_group("EDITOR")
        editor_box.setMinimumWidth(312)
        editor_layout = self._top_group_row(editor_box)
        self.toggle_library_btn = QPushButton("Biblioteca")
        self.toggle_library_btn.setObjectName("topNavButton")
        self.toggle_library_btn.setMinimumWidth(96)
        self.toggle_library_btn.clicked.connect(self._toggle_library_panel)
        self.toggle_inspector_btn = QPushButton("Inspector")
        self.toggle_inspector_btn.setObjectName("topNavButton")
        self.toggle_inspector_btn.setMinimumWidth(90)
        self.toggle_inspector_btn.clicked.connect(self._toggle_inspector_panel)
        self.toggle_composer_btn = QPushButton("Compositor")
        self.toggle_composer_btn.setObjectName("topNavButton")
        self.toggle_composer_btn.setMinimumWidth(102)
        self.toggle_composer_btn.clicked.connect(self._toggle_composer_panel)
        editor_layout.addWidget(self.toggle_library_btn)
        editor_layout.addWidget(self.toggle_inspector_btn)
        editor_layout.addWidget(self.toggle_composer_btn)
        layout.addWidget(editor_box, 1)

        tools_box = self._top_group("FERRAMENTAS")
        tools_box.setMinimumWidth(468)
        tools_layout = self._top_group_row(tools_box)
        import_btn = QPushButton("Importar")
        import_btn.setObjectName("topNavButton")
        import_btn.setMinimumWidth(78)
        import_btn.clicked.connect(self.import_requested.emit)
        img_btn = QPushButton("Imagens")
        img_btn.setObjectName("topNavButton")
        img_btn.setMinimumWidth(78)
        img_btn.clicked.connect(self.import_images_requested.emit)
        visual_editor_btn = QPushButton("Editor Visual")
        visual_editor_btn.setObjectName("topNavButton")
        visual_editor_btn.setMinimumWidth(112)
        visual_editor_btn.clicked.connect(self._open_visual_editor)
        observation_btn = QPushButton("Analisar")
        observation_btn.setObjectName("topNavButton")
        observation_btn.setMinimumWidth(76)
        observation_btn.clicked.connect(self.observation_requested.emit)
        diag_btn = QPushButton("Diagnóstico")
        diag_btn.setObjectName("topNavButton")
        diag_btn.setMinimumWidth(104)
        diag_btn.clicked.connect(self.diagnostics_requested.emit)
        tools_layout.addWidget(import_btn)
        tools_layout.addWidget(img_btn)
        tools_layout.addWidget(visual_editor_btn)
        tools_layout.addWidget(observation_btn)
        tools_layout.addWidget(diag_btn)
        layout.addWidget(tools_box, 2)

        export_box = self._top_group("EXPORTAÇÃO")
        export_box.setMinimumWidth(124)
        export_layout = self._top_group_row(export_box)
        export_btn = QPushButton("Gerar PDF")
        export_btn.setObjectName("primaryButton")
        export_btn.setMinimumWidth(96)
        export_btn.clicked.connect(self.export_pdf_requested.emit)
        export_layout.addWidget(export_btn)
        layout.addWidget(export_box, 0)

        return bar

    def _brand_logo_label(self) -> QLabel:
        label = QLabel()
        label.setObjectName("editorBrandLogo")
        label.setFixedSize(118, 58)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setToolTip("AXION")
        logo_path = Path(__file__).resolve().parents[2] / "assets" / "logo" / "axion_logo_official.png"
        fallback_path = Path(__file__).resolve().parents[2] / "assets" / "logo" / "axion_logo.png"
        pixmap = QPixmap(str(logo_path if logo_path.is_file() else fallback_path))
        if pixmap.isNull():
            label.setText("AXION")
            return label
        source = pixmap
        if pixmap.width() > 900 and pixmap.height() > 700:
            source = pixmap.copy(
                int(pixmap.width() * 0.29),
                int(pixmap.height() * 0.16),
                int(pixmap.width() * 0.42),
                int(pixmap.height() * 0.57),
            )
        label.setPixmap(
            source.scaled(
                label.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        return label

    def _top_group(self, title: str) -> QFrame:
        group = QFrame()
        group.setObjectName("editorTopGroup")
        outer = QVBoxLayout(group)
        outer.setContentsMargins(10, 4, 10, 8)
        outer.setSpacing(5)
        label = QLabel(title)
        label.setObjectName("editorTopGroupLabel")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(7)
        outer.addWidget(label)
        outer.addLayout(row)
        group._axion_row_layout = row
        return group

    @staticmethod
    def _top_group_row(group: QFrame) -> QHBoxLayout:
        return getattr(group, "_axion_row_layout", group.layout())

    def _library_panel(self) -> QFrame:
        panel = QFrame(); panel.setObjectName("editorSidePanel"); panel.setFixedWidth(312)
        panel.setMinimumWidth(312); panel.setMaximumWidth(312)
        layout = QVBoxLayout(panel); layout.setContentsMargins(16, 14, 16, 14); layout.setSpacing(11)
        title = QLabel("BIBLIOTECA"); title.setObjectName("panelTitle"); layout.addWidget(title)
        search_row = QHBoxLayout()
        search_row.setContentsMargins(0, 0, 0, 0)
        search_row.setSpacing(8)
        self.search_input = QLineEdit(); self.search_input.setObjectName("librarySearchField"); self.search_input.setPlaceholderText("Buscar código, peça, veículo..."); self.search_input.textChanged.connect(self._filter_tree); search_row.addWidget(self.search_input, 1)
        filter_btn = QPushButton("Filtro")
        filter_btn.setObjectName("iconToolButton")
        filter_btn.setToolTip("Filtrar biblioteca")
        filter_btn.clicked.connect(lambda: self.search_input.setFocus())
        search_row.addWidget(filter_btn, 0)
        layout.addLayout(search_row)
        hint = QLabel("Montadora → Veículo → Categoria → Produto"); hint.setObjectName("panelText"); layout.addWidget(hint)
        self.tree = LibraryTree(); self.tree.setObjectName("libraryTree"); self.tree.setHeaderHidden(True); self.tree.setUniformRowHeights(True)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._open_library_context_menu)
        self.tree.itemClicked.connect(self._library_item_clicked)
        self.tree.card_dropped_on_group.connect(self._move_card_to_group)
        self.tree.library_item_dropped.connect(self._handle_library_drop)
        layout.addWidget(self.tree, stretch=1)
        add_category_btn = QPushButton("+  Nova Categoria")
        add_category_btn.setObjectName("secondaryButton")
        add_category_btn.setToolTip("Crie ou reorganize categorias pelo menu de contexto da Biblioteca")
        layout.addWidget(add_category_btn)
        self._populate_tree("")
        return panel

    def _apply_panel_visibility(self, animate: bool = True) -> None:
        lib_hidden = bool(self.workspace.settings.get("ui_library_collapsed", False))
        right_panel = self._normalized_right_panel()
        if hasattr(self, "library_panel"):
            self._set_widget_visible(self.library_panel, not lib_hidden, animate=animate)
        if hasattr(self, "inspector_panel"):
            self._set_widget_visible(self.inspector_panel, right_panel == "inspector", animate=animate)
        if hasattr(self, "composer_panel"):
            self._set_widget_visible(self.composer_panel, right_panel == "composer", animate=animate)
        if hasattr(self, "toggle_library_btn"):
            self.toggle_library_btn.setText("Biblioteca ›" if lib_hidden else "‹ Biblioteca")
            self.toggle_library_btn.setProperty("active", not lib_hidden)
            self.toggle_library_btn.style().unpolish(self.toggle_library_btn)
            self.toggle_library_btn.style().polish(self.toggle_library_btn)
        if hasattr(self, "toggle_inspector_btn"):
            self.toggle_inspector_btn.setText("Inspector ›" if right_panel == "inspector" else "Inspector")
            self.toggle_inspector_btn.setProperty("active", right_panel == "inspector")
            self.toggle_inspector_btn.style().unpolish(self.toggle_inspector_btn)
            self.toggle_inspector_btn.style().polish(self.toggle_inspector_btn)
        if hasattr(self, "toggle_composer_btn"):
            self.toggle_composer_btn.setText("Compositor ›" if right_panel == "composer" else "Compositor")
            self.toggle_composer_btn.setProperty("active", right_panel == "composer")
            self.toggle_composer_btn.style().unpolish(self.toggle_composer_btn)
            self.toggle_composer_btn.style().polish(self.toggle_composer_btn)

    def _set_widget_visible(self, widget: QWidget, visible: bool, duration: int = 115, animate: bool = True) -> None:
        if not animate or not self.isVisible():
            widget.setGraphicsEffect(None)
            widget.setVisible(visible)
            return
        if visible:
            was_visible = widget.isVisible()
            widget.setVisible(True)
            if not was_visible:
                self._fade_widget(widget, 0.0, 1.0, duration)
            return
        if widget.isVisible():
            self._fade_widget(widget, 1.0, 0.0, max(80, duration - 25), hide_after=True)

    def _set_section_content_visible(self, content: QWidget, visible: bool) -> None:
        self._set_widget_visible(content, visible, 105)

    def _fade_widget(
        self,
        widget: QWidget,
        start: float,
        end: float,
        duration: int = 120,
        hide_after: bool = False,
    ) -> None:
        effect = QGraphicsOpacityEffect(widget)
        effect.setOpacity(start)
        widget.setGraphicsEffect(effect)
        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setDuration(duration)
        animation.setStartValue(start)
        animation.setEndValue(end)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._ux_animations.append(animation)

        def finish() -> None:
            if hide_after:
                widget.setVisible(False)
            widget.setGraphicsEffect(None)
            if animation in self._ux_animations:
                self._ux_animations.remove(animation)

        animation.finished.connect(finish)
        animation.start()

    def _initial_right_panel(self) -> str:
        panel = str(self.workspace.settings.get("active_right_panel") or "").strip().lower()
        if panel in {"inspector", "composer", "none"}:
            return panel
        return "none" if bool(self.workspace.settings.get("ui_inspector_collapsed", False)) else "inspector"

    def _normalized_right_panel(self) -> str:
        panel = str(getattr(self, "active_right_panel", "") or self.workspace.settings.get("active_right_panel") or "").strip().lower()
        if panel not in {"inspector", "composer", "none"}:
            panel = "inspector"
        self.active_right_panel = panel
        self.workspace.settings["active_right_panel"] = panel
        self.workspace.settings["ui_inspector_collapsed"] = panel != "inspector"
        return panel

    def _set_active_right_panel(self, panel: str) -> None:
        value = str(panel or "none").strip().lower()
        if value not in {"inspector", "composer", "none"}:
            value = "none"
        self.active_right_panel = value
        self.workspace.settings["active_right_panel"] = value
        self.workspace.settings["ui_inspector_collapsed"] = value != "inspector"
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._apply_panel_visibility()

    def _set_active_right_panel_preview_only(self, panel: str) -> None:
        """Troca o painel lateral em resposta ao clique no preview sem salvar/renderizar o workspace."""
        value = str(panel or "none").strip().lower()
        if value not in {"inspector", "composer", "none"}:
            value = "none"
        if value == getattr(self, "active_right_panel", ""):
            return
        self.active_right_panel = value
        self.workspace.settings["active_right_panel"] = value
        self.workspace.settings["ui_inspector_collapsed"] = value != "inspector"
        self._apply_panel_visibility()

    def _toggle_library_panel(self) -> None:
        self.workspace.settings["ui_library_collapsed"] = not bool(self.workspace.settings.get("ui_library_collapsed", False))
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._apply_panel_visibility()

    def _toggle_inspector_panel(self) -> None:
        self._set_active_right_panel("none" if self._normalized_right_panel() == "inspector" else "inspector")

    def _toggle_composer_panel(self) -> None:
        self._set_active_right_panel("none" if self._normalized_right_panel() == "composer" else "composer")

    def _open_library_context_menu(self, pos) -> None:
        item = self.tree.itemAt(pos)
        if not item:
            return
        menu = QMenu(self)
        uid = item.data(0, Qt.ItemDataRole.UserRole)
        group = item.data(0, Qt.ItemDataRole.UserRole + 1)
        if uid:
            edit_action = menu.addAction("Editar produto selecionado")
            edit_action.triggered.connect(lambda: self._select_card(str(uid), scroll_to=True))
            move_action = menu.addAction("Mover produto para este grupo...")
            move_action.triggered.connect(lambda: self._open_bulk_move_dialog(item.data(0, Qt.ItemDataRole.UserRole + 1), single_uid=str(uid)))
            menu.addSeparator()
            action = menu.addAction("Excluir produto")
            action.triggered.connect(lambda: self._delete_by_uid(str(uid)))
        elif group:
            automaker, vehicle, category = group
            rename_action = menu.addAction("Renomear / editar grupo...")
            rename_action.triggered.connect(lambda: self._open_rename_group_dialog(automaker, vehicle, category))
            move_action = menu.addAction("Mover / mesclar produtos deste grupo...")
            move_action.triggered.connect(lambda: self._open_bulk_move_dialog((automaker, vehicle, category)))
            menu.addSeparator()
            if category:
                label = "Excluir categoria"
            elif vehicle:
                label = "Excluir veículo"
            elif automaker:
                label = "Excluir montadora"
            else:
                label = "Excluir grupo"
            action = menu.addAction(label)
            action.triggered.connect(lambda: self._delete_by_group(automaker, vehicle, category))
        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def _confirm_delete(self, title: str, text: str) -> bool:
        box = QMessageBox(self)
        box.setObjectName("premiumDialog")
        box.setWindowTitle(title)
        box.setText(text)
        box.setInformativeText("Essa ação remove o item deste projeto. O arquivo original não será apagado do computador.")
        box.setStandardButtons(QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes)
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        box.button(QMessageBox.StandardButton.Yes).setText("Excluir")
        box.button(QMessageBox.StandardButton.Cancel).setText("Cancelar")
        return box.exec() == QMessageBox.StandardButton.Yes

    def _group_matches(self, card: dict, automaker: str, vehicle: str, category: str) -> bool:
        a, v, c = self._display_group(card)
        if automaker and a != automaker:
            return False
        if vehicle and v != vehicle:
            return False
        if category and c != category:
            return False
        return True

    def _cards_for_group(self, automaker: str, vehicle: str, category: str) -> list[dict]:
        return [card for card in self._all_cards if self._group_matches(card, automaker, vehicle, category)]

    def _known_values(self, level: str, automaker: str = "", vehicle: str = "") -> list[str]:
        values: set[str] = set()
        for card in self._all_cards:
            a, v, c = self._display_group(card)
            if level == "automaker":
                values.add(a)
            elif level == "vehicle" and (not automaker or a == automaker):
                values.add(v)
            elif level == "category" and (not automaker or a == automaker) and (not vehicle or v == vehicle):
                values.add(c)
        return sorted(x for x in values if x)

    def _open_rename_group_dialog(self, automaker: str, vehicle: str, category: str) -> None:
        dialog = QDialog(self)
        dialog.setObjectName("axionDialog")
        dialog.setWindowTitle("Editar grupo")
        dialog.setMinimumWidth(420)
        lay = QVBoxLayout(dialog); lay.setContentsMargins(22, 22, 22, 22); lay.setSpacing(10)
        title = QLabel("Editar organização"); title.setObjectName("panelTitle"); lay.addWidget(title)
        info = QLabel("Renomeia todos os produtos dentro do grupo selecionado.")
        info.setObjectName("panelText"); info.setWordWrap(True); lay.addWidget(info)
        fields = []
        for label, value in [("Montadora", automaker), ("Veículo", vehicle), ("Categoria", category)]:
            lab = QLabel(label); lab.setObjectName("fieldLabel"); lay.addWidget(lab)
            field = QLineEdit(); field.setObjectName("inspectorField"); field.setText(value or ""); lay.addWidget(field); fields.append(field)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Aplicar")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject); lay.addWidget(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        new_a, new_v, new_c = [f.text().strip() for f in fields]
        changed = 0
        for card in self._cards_for_group(automaker, vehicle, category):
            if automaker: card["automaker"] = self._normalize_automaker(new_a or automaker)
            if vehicle: card["vehicle"] = new_v or vehicle
            if category: card["category"] = new_c or category
            changed += 1
        self._after_catalog_mutation(f"{changed} produtos atualizados")

    def _open_bulk_move_dialog(self, group: tuple[str, str, str] | None, single_uid: str | None = None) -> None:
        if not group:
            return
        automaker, vehicle, category = group
        cards = [next((c for c in self._all_cards if str(c.get("__uid")) == single_uid), None)] if single_uid else self._cards_for_group(automaker, vehicle, category)
        cards = [c for c in cards if c]
        if not cards:
            return
        dialog = QDialog(self)
        dialog.setObjectName("axionDialog")
        dialog.setWindowTitle("Mover / mesclar produtos")
        dialog.setMinimumWidth(460)
        lay = QVBoxLayout(dialog); lay.setContentsMargins(22, 22, 22, 22); lay.setSpacing(10)
        title = QLabel("Mover / mesclar produtos"); title.setObjectName("panelTitle"); lay.addWidget(title)
        info = QLabel(f"Origem: {automaker or '—'} / {vehicle or '—'} / {category or '—'}\nProdutos afetados: {len(cards)}")
        info.setObjectName("panelText"); info.setWordWrap(True); lay.addWidget(info)

        def combo(label: str, values: list[str], current: str) -> QComboBox:
            lab = QLabel(label); lab.setObjectName("fieldLabel"); lay.addWidget(lab)
            cb = NoWheelComboBox(); cb.setObjectName("inspectorCombo"); cb.setEditable(True)
            for v in values: cb.addItem(v, v)
            if current and cb.findText(current) < 0: cb.addItem(current, current)
            cb.setCurrentText(current or "")
            lay.addWidget(cb); return cb

        automaker_combo = combo("Destino: montadora", self._known_values("automaker"), automaker)
        vehicle_combo = combo("Destino: veículo", self._known_values("vehicle", automaker), vehicle)
        category_combo = combo("Destino: categoria", self._known_values("category", automaker, vehicle), category)
        hint = QLabel("Escolha uma montadora, veículo ou categoria já existente para mesclar os produtos nesse grupo.")
        hint.setObjectName("panelText"); hint.setWordWrap(True); lay.addWidget(hint)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Mover tudo")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject); lay.addWidget(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        new_a = automaker_combo.currentText().strip()
        new_v = vehicle_combo.currentText().strip()
        new_c = category_combo.currentText().strip()
        final_a = new_a or automaker
        final_v = new_v or vehicle
        final_c = new_c or category
        self._apply_destination_to_cards(cards, final_a, final_v, final_c)
        self._after_catalog_mutation(f"{len(cards)} produtos movidos")
        self._navigate_preview_to_library_item(group=(final_a, final_v, final_c))

    def _delete_by_uid(self, uid: str) -> None:
        card = next((c for c in self._all_cards if str(c.get("__uid")) == uid), None)
        code = str(card.get("code") or "produto") if card else "produto"
        if not self._confirm_delete("Excluir produto", f"Excluir codigo interno {code}?"):
            return
        for page in self.workspace.pages:
            page["cards"] = [c for c in page.get("cards", []) if str(c.get("__uid")) != uid]
        if self._selected_uid == uid:
            self._selected_uid = None
        self._after_catalog_mutation("Produto excluído")

    def _delete_by_group(self, automaker: str, vehicle: str, category: str) -> None:
        label = category or vehicle or automaker or "grupo"
        if not self._confirm_delete("Excluir grupo", f"Excluir {label} e todos os produtos dentro dele?"):
            return
        for page in self.workspace.pages:
            kept = []
            for card in page.get("cards", []):
                a, v, c = self._display_group(card)
                if automaker and a != automaker:
                    kept.append(card); continue
                if vehicle and v != vehicle:
                    kept.append(card); continue
                if category and c != category:
                    kept.append(card); continue
            page["cards"] = kept
        self._selected_uid = None
        self._after_catalog_mutation("Grupo excluído")

    def _after_catalog_mutation(self, message: str) -> None:
        self._all_cards = self._collect_cards()
        self.workspace.settings["total_products"] = len(self._all_cards)
        self._preview_service.invalidate()
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._populate_tree(self.search_input.text() if hasattr(self, "search_input") else "")
        self._schedule_preview_refresh(delay=80)
        self._refresh_inspector_fields()
        self._set_side_status(message)

    def _set_side_status(self, message: str) -> None:
        text = f"✓ {message}"
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText(text)
        if hasattr(self, "composer_status"):
            self.composer_status.setText(text)

    def _save_workspace_snapshot(self) -> None:
        try:
            if self.project_path:
                self._workspace_engine.save(self.workspace, self.project_path)
        except Exception as exc:
            if hasattr(self, "inspector_status"):
                self.inspector_status.setText(f"Auto Save pendente: {exc}")
            if hasattr(self, "composer_status"):
                self.composer_status.setText(f"Auto Save pendente: {exc}")

    GENERIC_VEHICLE_WORDS = {
        "TAMPA", "ALARGADOR", "PARABARRO", "PARACHOQUE", "PARA-CHOQUE", "GRADE", "FAROL", "LANTERNA",
        "RETROVISOR", "MOLDURA", "SUPORTE", "GUIA", "FRISO", "PAINEL", "PUXADOR", "ESGUICHO",
        "DEFLETOR", "KIT", "SPOILER", "CAPA", "COBERTURA", "CROMO", "FRONTAL", "TRASEIRA", "LATERAL",
        "ALMA", "ARO", "ACABAMENTO", "QUEBRA", "MILHA"
    }

    @staticmethod
    def _normalize_year_group(value) -> str:
        text = str(value or "").strip()
        if not text:
            return ""
        years = re.findall(r"(?:19|20)\d{2}", text)
        if len(years) >= 2:
            return f"{years[0]} A {years[1]}"
        if len(years) == 1:
            return years[0]
        if re.search(r"ano\s+n[aã]o\s+informado|ano\s+nao\s+informado", text, re.IGNORECASE):
            return "Ano não informado"
        return text

    def _extract_year_group(self, card: dict) -> str:
        explicit_year = self._normalize_year_group(card.get("year_group") or card.get("__year_group"))
        if explicit_year:
            return explicit_year
        text = str(card.get("description") or "")
        years = re.findall(r"(?:19|20)\d{2}", text)
        if len(years) >= 2:
            return f"{years[0]} A {years[1]}"
        if len(years) == 1:
            return years[0]
        return "Ano não informado"

    def _display_group(self, card: dict) -> tuple[str, str, str]:
        automaker = self._normalize_automaker(card.get("automaker"))
        raw_vehicle = str(card.get("vehicle") or "").strip()
        raw_category = str(card.get("category") or "").strip()
        category = raw_category or "Sem categoria"
        upper_vehicle = raw_vehicle.upper().strip()
        first_word = upper_vehicle.split()[0] if upper_vehicle else ""

        # Termos de peca nao podem virar nomes de veiculo.
        if not raw_vehicle or first_word in self.GENERIC_VEHICLE_WORDS or upper_vehicle in self.GENERIC_VEHICLE_WORDS:
            inferred_from_vehicle = self._infer_vehicle_from_text(upper_vehicle)
            inferred_from_desc = self._infer_vehicle_from_description(card)
            vehicle = inferred_from_vehicle or inferred_from_desc or "Sem veículo / revisar"
            if (not raw_category or raw_category.upper().strip() in {"SEM CATEGORIA", "OUTROS"}) and first_word in self.GENERIC_VEHICLE_WORDS:
                category = first_word.title()
        else:
            inferred_from_vehicle = self._infer_vehicle_from_text(upper_vehicle)
            vehicle = inferred_from_vehicle or raw_vehicle

        if self._uses_year_grouping():
            year = self._extract_year_group(card)
            vehicle = f"{vehicle} • {year}"
        return automaker, vehicle, category

    def _uses_year_grouping(self) -> bool:
        return "ano" in str(self.workspace.settings.get("catalog_group") or "").lower()

    @staticmethod
    def _normalize_automaker(value) -> str:
        text = str(value or "Sem montadora").strip().upper()
        aliases = {"VW":"VOLKSWAGEN", "VOLKS":"VOLKSWAGEN", "GM":"CHEVROLET", "CHEVROLET/GM":"CHEVROLET", "M. BENZ":"MERCEDES", "MERCEDES BENZ":"MERCEDES"}
        return aliases.get(text, text)


    @classmethod
    def _infer_vehicle_from_text(cls, text: str) -> str | None:
        text = str(text or "").upper()
        known_models = [
            "GOL VOYAGE", "GOL G7", "GOL G6", "GOL G5", "GOL G4", "GOL G3", "GOLF GTI", "GOLF", "VOYAGE",
            "FOX SPACEFOX", "SPACEFOX", "CROSSFOX", "FOX", "AMAROK", "JETTA", "POLO VIRTUS", "VIRTUS", "POLO",
            "C4 PALLAS", "C4 CACTUS", "C4 LOUNGE", "C4", "C3 AIRCROSS", "C3", "BERLINGO",
            "A3", "A4", "X1", "320 SERIE 3", "SERIE 3", "KANGOO", "KWID", "SANDERO", "LOGAN", "DUSTER",
            "COROLLA", "HILUX", "SW4", "CIVIC", "FIT", "HR-V", "HB20", "ONIX", "PRISMA", "CRUZE", "S10",
            "RANGER", "ECOSPORT", "FIESTA", "KA", "FOCUS", "UNO", "PALIO", "STRADA", "SIENA", "TORO",
            "RENEGADE", "COMPASS", "FRONTIER", "KICKS"
        ]
        padded = f" {text} "
        for model in known_models:
            if f" {model} " in padded:
                return model.title()
        return None

    @classmethod
    def _infer_vehicle_from_description(cls, card: dict) -> str | None:
        """Infere veículo sem transformar tipo de peça em modelo.

        Corrige casos como "FRONTAL GOLF", "CAPA AMAROK", "GRADE C4 PALLAS":
        a peça fica como categoria e o veículo vira Golf/Amarok/C4 Pallas.
        """
        desc = str(card.get("description") or "").upper()
        inferred = cls._infer_vehicle_from_text(desc)
        if inferred:
            return inferred

        return None

    def _populate_tree(self, query: str) -> None:
        expanded = set()
        if hasattr(self, "tree"):
            for i in range(self.tree.topLevelItemCount()):
                item = self.tree.topLevelItem(i)
                if item.isExpanded(): expanded.add(item.text(0).split("  (")[0])
        self.tree.clear()
        query = (query or "").strip().lower()
        grouped: dict[str, dict[str, dict[str, list[dict]]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
        for card in self._all_cards:
            searchable = " ".join(str(card.get(k, "")) for k in ["code", "description", "brand", "automaker", "vehicle", "category", "manufacturer_code"]).lower()
            if query and query not in searchable:
                continue
            automaker, vehicle, category = self._display_group(card)
            grouped[automaker][vehicle][category].append(card)
        for automaker in self._sort_automakers(grouped):
            a_total = sum(len(cards) for vehicles in grouped[automaker].values() for cards in vehicles.values())
            a_item = QTreeWidgetItem([f"{automaker}  ({a_total})"]); a_item.setData(0, Qt.ItemDataRole.UserRole + 1, (automaker, "", "")); a_item.setFlags(a_item.flags() | Qt.ItemFlag.ItemIsDropEnabled | Qt.ItemFlag.ItemIsDragEnabled); self.tree.addTopLevelItem(a_item)
            for vehicle in self._sort_vehicles(grouped[automaker]):
                v_total = sum(len(cards) for cards in grouped[automaker][vehicle].values())
                v_item = QTreeWidgetItem([f"{vehicle}  ({v_total})"]); v_item.setData(0, Qt.ItemDataRole.UserRole + 1, (automaker, vehicle, "")); v_item.setFlags(v_item.flags() | Qt.ItemFlag.ItemIsDropEnabled | Qt.ItemFlag.ItemIsDragEnabled); a_item.addChild(v_item)
                for category in sorted(grouped[automaker][vehicle].keys()):
                    cards = grouped[automaker][vehicle][category]
                    c_item = QTreeWidgetItem([f"{category}  ({len(cards)})"]); c_item.setData(0, Qt.ItemDataRole.UserRole + 1, (automaker, vehicle, category)); c_item.setFlags(c_item.flags() | Qt.ItemFlag.ItemIsDropEnabled | Qt.ItemFlag.ItemIsDragEnabled); v_item.addChild(c_item)
                    for card in cards[:60]:
                        code = str(card.get("code") or "S/C"); desc = str(card.get("description") or "")[:42]
                        p_item = QTreeWidgetItem([f"Codigo interno {code} — {desc}"])
                        p_item.setData(0, Qt.ItemDataRole.UserRole, str(card.get("__uid")))
                        p_item.setData(0, Qt.ItemDataRole.UserRole + 1, (automaker, vehicle, category))
                        p_item.setFlags(p_item.flags() | Qt.ItemFlag.ItemIsDragEnabled)
                        c_item.addChild(p_item)
                    if len(cards) > 60: c_item.addChild(QTreeWidgetItem([f"+ {len(cards)-60} produtos"]))
            if query or automaker in expanded or self.tree.topLevelItemCount() <= 6:
                a_item.setExpanded(True)


    def _sort_automakers(self, grouped):
        mode = self.workspace.settings.get("catalog_sort", "Alfabética")
        keys = list(grouped.keys())
        if mode == "Quantidade de produtos":
            return sorted(keys, key=lambda a: sum(len(cards) for vehicles in grouped[a].values() for cards in vehicles.values()), reverse=True)
        if mode == "Quantidade de veículos":
            return sorted(keys, key=lambda a: len(grouped[a]), reverse=True)
        return sorted(keys)

    def _sort_vehicles(self, vehicles):
        mode = self.workspace.settings.get("catalog_sort", "Alfabética")
        keys = list(vehicles.keys())
        def product_count(value):
            if isinstance(value, dict):
                return sum(len(cards) for cards in value.values())
            if isinstance(value, list):
                return len(value)
            return 0
        if mode == "Quantidade de produtos":
            return sorted(keys, key=lambda v: product_count(vehicles[v]), reverse=True)
        return sorted(keys)

    def _filter_tree(self, text: str) -> None:
        self._pending_tree_query = text or ""
        self._tree_filter_timer.start()

    def _library_item_clicked(self, item: QTreeWidgetItem) -> None:
        uid = item.data(0, Qt.ItemDataRole.UserRole)
        group = item.data(0, Qt.ItemDataRole.UserRole + 1)
        if group:
            self._active_filter_group = group
            self._refresh_inspector_fields()
            self._navigate_preview_to_library_item(group=group)
        if uid:
            self._select_card(str(uid), scroll_to=True)
            self._navigate_preview_to_library_item(uid=str(uid), group=group)

    def select_product_by_uid(self, uid: str) -> bool:
        uid = str(uid or "").strip()
        if not uid:
            return False
        card = next((item for item in self._all_cards if str(item.get("__uid") or "") == uid), None)
        if card is None and uid.startswith("index:"):
            try:
                card = self._all_cards[int(uid.split(":", 1)[1]) - 1]
            except (IndexError, TypeError, ValueError):
                card = None
        if card is None:
            return False
        uid = str(card.get("__uid") or uid)
        self.workspace.settings["ui_library_collapsed"] = False
        self.active_right_panel = "inspector"
        self.workspace.settings["active_right_panel"] = "inspector"
        self.workspace.settings["ui_inspector_collapsed"] = False
        self._apply_panel_visibility()
        if hasattr(self, "search_input"):
            self.search_input.setText("")
        self._populate_tree("")
        group = self._display_group(card)
        tree_item = self._find_tree_product_item(uid)
        if tree_item:
            parent = tree_item.parent()
            while parent:
                parent.setExpanded(True)
                parent = parent.parent()
            self.tree.setCurrentItem(tree_item)
            self.tree.scrollToItem(tree_item, QAbstractItemView.ScrollHint.PositionAtCenter)
        self._select_card(uid, scroll_to=True)
        self._navigate_preview_to_library_item(uid=uid, group=group)
        return True

    def _find_tree_product_item(self, uid: str) -> QTreeWidgetItem | None:
        def walk(item: QTreeWidgetItem) -> QTreeWidgetItem | None:
            if str(item.data(0, Qt.ItemDataRole.UserRole) or "") == uid:
                return item
            for index in range(item.childCount()):
                found = walk(item.child(index))
                if found:
                    return found
            return None

        for index in range(self.tree.topLevelItemCount()):
            found = walk(self.tree.topLevelItem(index))
            if found:
                return found
        return None

    def _navigate_preview_to_library_item(
        self,
        uid: str | None = None,
        group: tuple[str, str, str] | None = None,
    ) -> None:
        target = self._find_preview_page_for_library_item(uid=uid, group=group)
        if target is None:
            return
        self._preview_page_index = target
        self.workspace.settings["preview_page_index"] = target
        self._preview_service.invalidate()
        self._render_canvas()

    def _find_preview_page_for_library_item(
        self,
        uid: str | None = None,
        group: tuple[str, str, str] | None = None,
    ) -> int | None:
        try:
            document = CatalogPdfBuilder().build_from_workspace(self.workspace)
        except Exception:
            return None
        group = group or ("", "", "")
        automaker, vehicle, category = group
        target_uids: set[str] = set()
        if uid:
            target_uids.add(str(uid))
        if group:
            for source_card in self._cards_for_group(automaker, vehicle, category):
                source_uid = str(source_card.get("__uid") or "").strip()
                if source_uid:
                    target_uids.add(source_uid)
        if target_uids:
            for page_index, page in enumerate(document.pages):
                if page.kind != PageKind.CATALOG:
                    continue
                for block in page.items:
                    for card in block.get("cards", []):
                        source_uids = {str(value) for value in card.get("__source_uids") or []}
                        card_uid = str(card.get("__uid") or "")
                        if card_uid in target_uids or source_uids.intersection(target_uids):
                            return page_index
        for page_index, page in enumerate(document.pages):
            if page.kind != PageKind.CATALOG:
                continue
            if automaker and str(page.title).upper().strip() != str(automaker).upper().strip():
                continue
            for block in page.items:
                block_vehicle = str(block.get("vehicle") or "")
                if vehicle and block_vehicle != vehicle and str(vehicle).upper() not in block_vehicle.upper():
                    continue
                for card in block.get("cards", []):
                    if category:
                        _, _, card_category = self._display_group(card)
                        if card_category != category:
                            continue
                    return page_index
        return None

    def _canvas_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("canvasArea")
        panel.setMinimumWidth(560)
        panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        toolbar_frame = QFrame()
        toolbar_frame.setObjectName("previewToolbar")
        toolbar = QHBoxLayout(toolbar_frame)
        toolbar.setContentsMargins(14, 8, 14, 8)
        toolbar.setSpacing(9)
        toolbar.addStretch(1)

        self.preview_previous_button = QPushButton("‹")
        self.preview_previous_button.setObjectName("previewNavButton")
        self.preview_previous_button.setToolTip("Página anterior")
        self.preview_previous_button.clicked.connect(lambda: self._change_preview_page(-1))
        toolbar.addWidget(self.preview_previous_button)

        self.preview_page_label = QLabel("Página 1 / 1")
        self.preview_page_label.setObjectName("canvasBadge")
        self.preview_page_label.setMinimumWidth(110)
        self.preview_page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        toolbar.addWidget(self.preview_page_label)

        self.preview_next_button = QPushButton("›")
        self.preview_next_button.setObjectName("previewNavButton")
        self.preview_next_button.setToolTip("Próxima página")
        self.preview_next_button.clicked.connect(lambda: self._change_preview_page(1))
        toolbar.addWidget(self.preview_next_button)
        toolbar.addSpacing(18)

        zoom_label = QLabel("Zoom")
        zoom_label.setObjectName("toolbarTinyLabel")
        toolbar.addWidget(zoom_label)
        self.preview_zoom_slider = QSlider(Qt.Orientation.Horizontal)
        self.preview_zoom_slider.setObjectName("previewZoomSlider")
        self.preview_zoom_slider.setRange(50, 200)
        self.preview_zoom_slider.setSingleStep(5)
        self.preview_zoom_slider.setPageStep(10)
        self.preview_zoom_slider.setFixedWidth(190)
        self.preview_zoom_slider.setValue(self._preview_zoom_percent)
        self.preview_zoom_slider.valueChanged.connect(self._set_preview_zoom)
        toolbar.addWidget(self.preview_zoom_slider)
        self.preview_zoom_label = QLabel(f"{self._preview_zoom_percent}%")
        self.preview_zoom_label.setObjectName("canvasBadge")
        self.preview_zoom_label.setMinimumWidth(54)
        self.preview_zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        toolbar.addWidget(self.preview_zoom_label)
        toolbar.addStretch(1)

        layout.addWidget(toolbar_frame)

        self.canvas_scroll = QScrollArea()
        self.canvas_scroll.setWidgetResizable(True)
        self.canvas_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.canvas_scroll.setObjectName("canvasScrollArea")
        self.canvas_content = QWidget()
        self.canvas_content.setObjectName("canvasContent")
        self.canvas_layout = QVBoxLayout(self.canvas_content)
        self.canvas_layout.setSpacing(20)
        self.canvas_layout.setContentsMargins(34, 26, 34, 30)
        self.canvas_scroll.setWidget(self.canvas_content)
        layout.addWidget(self.canvas_scroll)
        self._render_canvas()
        return panel

    def _preview_toolbar_combo(
        self,
        title: str,
        items: list[tuple[object, str]],
        current: object | None,
        width: int,
    ) -> NoWheelComboBox:
        combo = NoWheelComboBox()
        combo.setObjectName("previewToolbarCombo")
        combo.setToolTip(title)
        combo.setFixedWidth(width)
        for value, label in items:
            combo.addItem(label, value)
        if current is not None:
            index = combo.findData(current)
            combo.setCurrentIndex(index if index >= 0 else 0)
        return combo

    def _set_preview_toolbar_layout(self) -> None:
        if not hasattr(self, "preview_layout_combo"):
            return
        self._catalog_composer.update_layout(
            str(self.preview_layout_combo.currentData() or LayoutStrategy.CURRENT_BEHAVIOR.value)
        )
        self._apply_catalog_composer_to_workspace()
        if hasattr(self, "composer_layout_combo"):
            previous = self.composer_layout_combo.blockSignals(True)
            index = self.composer_layout_combo.findData(self.preview_layout_combo.currentData())
            if index >= 0:
                self.composer_layout_combo.setCurrentIndex(index)
            self.composer_layout_combo.blockSignals(previous)
            self._apply_composer_column_support()
        self._after_composer_setting_changed("Layout atualizado pela toolbar")

    def _set_preview_toolbar_columns(self) -> None:
        if not hasattr(self, "preview_columns_combo"):
            return
        value = int(self.preview_columns_combo.currentData() or 0)
        if not value:
            return
        self.workspace.settings["preview_columns"] = value
        if hasattr(self, "composer_columns_combo"):
            previous = self.composer_columns_combo.blockSignals(True)
            index = self.composer_columns_combo.findData(value)
            if index >= 0:
                self.composer_columns_combo.setCurrentIndex(index)
            self.composer_columns_combo.blockSignals(previous)
        self._preview_service.invalidate()
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._schedule_preview_refresh(delay=120)

    def _set_preview_toolbar_density(self) -> None:
        if not hasattr(self, "preview_density_combo"):
            return
        value = str(self.preview_density_combo.currentData() or "comfortable")
        self.workspace.settings["catalog_card_density"] = value
        if hasattr(self, "composer_density_combo"):
            previous = self.composer_density_combo.blockSignals(True)
            index = self.composer_density_combo.findData(value)
            if index >= 0:
                self.composer_density_combo.setCurrentIndex(index)
            self.composer_density_combo.blockSignals(previous)
        self._preview_service.invalidate()
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._schedule_preview_refresh(delay=120)

    def _set_preview_toolbar_appearance(self) -> None:
        if not hasattr(self, "preview_appearance_combo"):
            return
        value = str(self.preview_appearance_combo.currentData() or "axion_premium")
        self._catalog_composer.update_appearance(value)
        self._apply_catalog_composer_to_workspace()
        if hasattr(self, "composer_appearance_combo"):
            previous = self.composer_appearance_combo.blockSignals(True)
            index = self.composer_appearance_combo.findData(value)
            if index >= 0:
                self.composer_appearance_combo.setCurrentIndex(index)
            self.composer_appearance_combo.blockSignals(previous)
        self._after_composer_setting_changed("Aparência atualizada pela toolbar")

    def _render_canvas(self) -> None:
        self._clear_layout(self.canvas_layout)
        loading = QLabel("Renderizando página selecionada em segundo plano...")
        loading.setObjectName("emptyState")
        loading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.canvas_layout.addWidget(loading, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.canvas_layout.addStretch()
        self._preview_service.request_page(self.workspace, self._preview_page_index)

    def _change_preview_page(self, delta: int) -> None:
        target = max(
            0,
            min(self._preview_page_index + delta, self._preview_total_pages - 1),
        )
        if target == self._preview_page_index:
            return
        self._preview_page_index = target
        self.workspace.settings["preview_page_index"] = target
        self._render_canvas()

    def _on_preview_ready(
        self,
        page_index: int,
        png_data: object,
        total_pages: int,
        from_cache: bool,
    ) -> None:
        self._preview_page_index = page_index
        self._preview_total_pages = max(1, total_pages)
        self.workspace.settings["preview_page_index"] = page_index
        self.preview_page_label.setText(
            f"Página {page_index + 1} / {self._preview_total_pages}"
        )
        self.preview_previous_button.setEnabled(page_index > 0)
        self.preview_next_button.setEnabled(page_index + 1 < self._preview_total_pages)
        pixmap = QPixmap()
        if not pixmap.loadFromData(bytes(png_data), "PNG"):
            self._on_preview_failed("A imagem de preview retornada é inválida.")
            return
        self._preview_source_pixmap = pixmap
        self._draw_preview_pixmap(page_index)

    def _set_preview_zoom(self, value: int) -> None:
        zoom = max(50, min(200, int(value or 100)))
        if zoom == self._preview_zoom_percent and self.preview_zoom_label.text() == f"{zoom}%":
            return
        self._preview_zoom_percent = zoom
        self.workspace.settings["preview_zoom_percent"] = zoom
        self.preview_zoom_label.setText(f"{zoom}%")
        if not self._preview_source_pixmap.isNull():
            self._draw_preview_pixmap(self._preview_page_index)

    def _draw_preview_pixmap(self, page_index: int) -> None:
        if self._preview_source_pixmap.isNull():
            return
        zoom = max(50, min(200, int(self._preview_zoom_percent or 100)))
        source = self._preview_source_pixmap
        target_width = max(1, int(source.width() * zoom / 100))
        target_height = max(1, int(source.height() * zoom / 100))
        pixmap = source.scaled(
            target_width,
            target_height,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._clear_layout(self.canvas_layout)
        frame = QFrame()
        frame.setObjectName("pdfPreviewPage")
        frame.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        frame.setFixedSize(pixmap.width() + 32, pixmap.height() + 32)
        shadow = QGraphicsDropShadowEffect(frame)
        shadow.setBlurRadius(46)
        shadow.setOffset(0, 16)
        shadow.setColor(QColor(0, 0, 0, 205))
        frame.setGraphicsEffect(shadow)
        frame_layout = QVBoxLayout(frame)
        frame_layout.setContentsMargins(16, 16, 16, 16)
        image_label = InteractivePreviewLabel()
        image_label.setObjectName("pdfPreviewImage")
        image_label.setPixmap(pixmap)
        image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        image_label.setFixedSize(pixmap.size())
        image_label.set_regions(self._preview_hit_regions(page_index, pixmap.width(), pixmap.height()))
        image_label.set_selected_key(str(self.workspace.settings.get("preview_selected_region") or ""))
        image_label.region_clicked.connect(self._on_preview_region_clicked)
        self.preview_image_label = image_label
        frame_layout.addWidget(image_label)
        self.canvas_layout.addWidget(frame, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.canvas_layout.addStretch()
        self._fade_widget(image_label, 0.0, 1.0, 125)

    def _on_preview_failed(self, message: str) -> None:
        self._clear_layout(self.canvas_layout)
        error = QLabel(f"Não foi possível gerar o preview: {message}")
        error.setObjectName("emptyState")
        error.setWordWrap(True)
        self.canvas_layout.addWidget(error, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.canvas_layout.addStretch()

    def _preview_hit_regions(self, page_index: int, pixmap_width: int, pixmap_height: int) -> list[PreviewHitRegion]:
        try:
            document = CatalogPdfBuilder().build_from_workspace(self.workspace)
        except Exception:
            return []
        if page_index < 0 or page_index >= len(document.pages):
            return []
        page = document.pages[page_index]
        if page.kind != PageKind.CATALOG:
            return []

        context = DESIGN_REGISTRY.layout_context(
            document.title,
            page.title,
            document.settings,
            document.columns,
        )
        scale_x = float(pixmap_width) / float(context.page.width)
        scale_y = float(pixmap_height) / float(context.page.height)
        regions: list[PreviewHitRegion] = []

        def rect(x1: float, y1: float, x2: float, y2: float) -> QRectF:
            left = max(0.0, min(float(x1), float(x2)) * scale_x)
            top = max(0.0, min(float(y1), float(y2)) * scale_y)
            right = min(float(pixmap_width), max(float(x1), float(x2)) * scale_x)
            bottom = min(float(pixmap_height), max(float(y1), float(y2)) * scale_y)
            return QRectF(left, top, max(1.0, right - left), max(1.0, bottom - top))

        start_x, end_x = self._preview_content_bounds(context, include_sidebar=True)
        header_left, _header_right = self._preview_content_bounds(context, include_sidebar=False)
        automaker = str(page.title or "").strip()
        header_logo = rect(header_left, 10, header_left + context.header_footer.logo_width + 20, 150)
        regions.append(
            PreviewHitRegion(
                key=f"logo:{automaker}",
                kind="logo",
                rect=header_logo,
                label="Logo",
                payload={"automaker": automaker, "group": (automaker, "", "")},
                priority=70,
            )
        )

        y = context.page.content_top
        category_header_h = self._preview_category_header_height(context)
        if category_header_h:
            regions.append(
                PreviewHitRegion(
                    key=f"category-header:{automaker}",
                    kind="category",
                    rect=rect(start_x, y, end_x, y + category_header_h),
                    label="Categoria",
                    payload={"automaker": automaker, "group": (automaker, "", "")},
                    priority=48,
                )
            )
            y += category_header_h + 16

        card_width = int(
            (
                end_x
                - start_x
                - context.cards.gap_x * (context.cards.columns - 1)
            )
            / context.cards.columns
        )
        show_vehicle_heading = self._preview_composition_flag(context, "pdf_show_vehicle_on_category", True)
        for block_index, block in enumerate(page.items or []):
            block_vehicle = str(block.get("vehicle") or "Sem veiculo").strip()
            cards = list(block.get("cards", []) or [])
            if not cards:
                continue
            group = self._group_from_preview_card(cards[0], fallback=(automaker, block_vehicle, ""))
            required = context.cards.block_height(len(cards))
            if not show_vehicle_heading:
                required -= context.cards.heading_height + context.cards.heading_gap
            if show_vehicle_heading:
                heading_top = y
                heading_bottom = y + context.cards.heading_height
                regions.append(
                    PreviewHitRegion(
                        key=f"hero:{automaker}:{block_vehicle}:{block_index}",
                        kind="hero",
                        rect=rect(start_x, heading_top, end_x, heading_bottom),
                        label="Hero",
                        payload={
                            "automaker": automaker,
                            "vehicle": block_vehicle,
                            "group": (group[0], group[1], ""),
                        },
                        priority=32,
                    )
                )
                regions.extend(
                    self._preview_vehicle_heading_regions(
                        context,
                        rect,
                        start_x,
                        heading_top,
                        end_x,
                        block_vehicle,
                        cards,
                        group,
                    )
                )
                cards_y = heading_bottom + context.cards.heading_gap
            else:
                cards_y = y

            for card_index, item in enumerate(cards):
                column = card_index % context.cards.columns
                row = card_index // context.cards.columns
                card_x = start_x + column * (card_width + context.cards.gap_x)
                card_y = cards_y + row * (context.cards.card_height + context.cards.gap_y)
                uid = self._preview_selectable_uid(item)
                card_group = self._group_from_preview_card(item, fallback=group)
                regions.append(
                    PreviewHitRegion(
                        key=f"card:{uid or block_index}:{card_index}",
                        kind="card",
                        rect=rect(card_x, card_y, card_x + card_width, card_y + context.cards.card_height),
                        label="Card",
                        payload={"uid": uid, "group": card_group, "card": item},
                        priority=20,
                    )
                )
                category = str(card_group[2] or "").strip()
                if category:
                    category_h = min(58, max(34, int(context.cards.card_height * 0.16)))
                    regions.append(
                        PreviewHitRegion(
                            key=f"category:{card_group[0]}:{card_group[1]}:{category}:{card_index}",
                            kind="category",
                            rect=rect(card_x, card_y, card_x + card_width, card_y + category_h),
                            label="Categoria",
                            payload={"group": card_group, "category": category},
                            priority=42,
                        )
                    )
            y += required
        return regions

    def _preview_vehicle_heading_regions(
        self,
        context,
        rect_factory,
        x: int,
        y: int,
        end_x: int,
        vehicle: str,
        cards: list[dict],
        group: tuple[str, str, str],
    ) -> list[PreviewHitRegion]:
        heading_h = context.cards.heading_height
        raw_vehicle = self._raw_vehicle_name(vehicle) or vehicle
        image_path = self._preview_vehicle_image_path(context.settings, context.section, raw_vehicle)
        has_vehicle_media = bool(image_path) and heading_h >= 240
        regions: list[PreviewHitRegion] = []
        if has_vehicle_media:
            logo_size = int(context.style.get("hero_logo_size", 138) or 138)
            image_ratio = float(context.style.get("hero_image_ratio", 0.48) or 0.48)
            logo_box = rect_factory(x + 30, y + 22, x + 30 + logo_size, y + 22 + logo_size)
            car_box = (
                int(end_x - max(440, (end_x - x) * image_ratio)),
                y + 88,
                end_x - 28,
                y + heading_h - 30,
            )
            vehicle_box = rect_factory(car_box[0], car_box[1], car_box[2], car_box[3])
        elif heading_h >= 100:
            logo_box = rect_factory(x + 26, y + 22, x + 96, y + 86)
            vehicle_box = QRectF()
        else:
            logo_box = QRectF()
            vehicle_box = QRectF()

        if not logo_box.isNull():
            regions.append(
                PreviewHitRegion(
                    key=f"hero-logo:{group[0]}:{group[1]}",
                    kind="logo",
                    rect=logo_box,
                    label="Logo",
                    payload={"automaker": group[0], "group": (group[0], "", "")},
                    priority=74,
                )
            )
        if not vehicle_box.isNull():
            regions.append(
                PreviewHitRegion(
                    key=f"vehicle-image:{group[0]}:{group[1]}",
                    kind="vehicle_image",
                    rect=vehicle_box,
                    label="Veiculo",
                    payload={
                        "automaker": group[0],
                        "vehicle": group[1],
                        "raw_vehicle": raw_vehicle,
                        "group": (group[0], group[1], ""),
                    },
                    priority=76,
                )
            )
        return regions

    def _preview_content_bounds(self, context, include_sidebar: bool = True) -> tuple[int, int]:
        left = context.page.margin
        right = context.page.width - context.page.margin - 18
        sidebar_width = context.header_footer.sidebar_width if include_sidebar else 0
        if sidebar_width:
            if context.header_footer.sidebar_position == "left":
                left += sidebar_width + 24
            else:
                right -= sidebar_width + 10
        return left, right

    def _preview_composition_flag(self, context, key: str, default: bool) -> bool:
        if not bool(context.settings.get("pdf_composition_runtime_enabled", False)):
            return default
        return bool(context.settings.get(key, default))

    def _preview_category_header_height(self, context) -> int:
        if not bool(context.settings.get("pdf_composition_runtime_enabled", False)):
            return 0
        show_banner = bool(context.settings.get("pdf_show_category_banner", False))
        show_description = bool(context.settings.get("pdf_show_category_description", False))
        show_image = bool(context.settings.get("pdf_show_category_image", False))
        if not (show_banner or show_description or show_image):
            return 0
        return 86 if show_banner else 64

    def _preview_vehicle_image_path(self, settings: dict, automaker: str, vehicle: str) -> str:
        images = settings.get("vehicle_images") or {}
        if not isinstance(images, dict):
            return ""
        candidates = [
            self._asset_key(automaker, vehicle),
            self._asset_key(automaker, str(vehicle or "").upper()),
            self._asset_key("", vehicle),
            str(vehicle or "").strip().upper(),
        ]
        for key in candidates:
            path = str(images.get(key) or "").strip()
            if path and Path(path).is_file():
                return path
        return ""

    def _preview_selectable_uid(self, item: dict) -> str:
        uid = str(item.get("__uid") or "").strip()
        if uid and any(str(card.get("__uid") or "") == uid for card in self._all_cards):
            return uid
        for source_uid in item.get("__source_uids") or []:
            candidate = str(source_uid or "").strip()
            if candidate and any(str(card.get("__uid") or "") == candidate for card in self._all_cards):
                return candidate
        return uid

    def _group_from_preview_card(
        self,
        item: dict,
        fallback: tuple[str, str, str] = ("", "", ""),
    ) -> tuple[str, str, str]:
        uid = self._preview_selectable_uid(item)
        if uid:
            source = next((card for card in self._all_cards if str(card.get("__uid") or "") == uid), None)
            if source is not None:
                return self._display_group(source)
        try:
            group = self._display_group(item)
        except Exception:
            group = fallback
        return (
            group[0] or fallback[0],
            group[1] or fallback[1],
            group[2] or fallback[2],
        )

    def _on_preview_region_clicked(self, region: PreviewHitRegion) -> None:
        current_key = str(self.workspace.settings.get("preview_selected_region") or "")
        if current_key == region.key:
            self.workspace.settings["preview_selected_region"] = ""
            self.workspace.settings["preview_selected_kind"] = ""
            self._selected_uid = None
            if hasattr(self, "preview_image_label"):
                self.preview_image_label.set_selected_key("")
            self._set_selection_status("Nenhum item selecionado no Preview")
            return

        self.workspace.settings["preview_selected_region"] = region.key
        self.workspace.settings["preview_selected_kind"] = region.kind
        if hasattr(self, "preview_image_label"):
            self.preview_image_label.set_selected_key(region.key)
        payload = dict(region.payload or {})
        group = self._coerce_group(payload.get("group"))

        if region.kind == "logo":
            automaker = str(payload.get("automaker") or group[0] or "").strip()
            self._select_preview_group(
                (automaker, "", ""),
                panel="composer",
                focus="brand",
                message=f"Logo selecionado no Preview: {automaker or 'marca'}",
            )
            return

        if region.kind in {"vehicle_image", "hero"}:
            self._select_preview_group(
                (group[0], group[1], ""),
                panel="composer",
                focus="vehicle",
                message=f"Veiculo selecionado no Preview: {' '.join(part for part in group[:2] if part)}",
            )
            return

        if region.kind == "category":
            self._select_preview_group(
                group,
                panel="inspector",
                focus="category",
                message=f"Categoria selecionada no Preview: {group[2] or group[0] or 'catalogo'}",
            )
            return

        if region.kind == "card":
            uid = str(payload.get("uid") or "").strip()
            if uid:
                self._select_preview_card(uid, group)
            else:
                self._select_preview_group(
                    group,
                    panel="inspector",
                    focus="card",
                    message="Grupo do card selecionado no Preview",
                )

    @staticmethod
    def _coerce_group(value) -> tuple[str, str, str]:
        if isinstance(value, (tuple, list)):
            parts = [str(item or "").strip() for item in value[:3]]
            while len(parts) < 3:
                parts.append("")
            return parts[0], parts[1], parts[2]
        return "", "", ""

    def _select_preview_card(self, uid: str, group: tuple[str, str, str]) -> None:
        uid = str(uid or "").strip()
        if not uid:
            return
        card = next((item for item in self._all_cards if str(item.get("__uid") or "") == uid), None)
        if card is None:
            return
        group = group if any(group) else self._display_group(card)
        self._selected_uid = uid
        self._active_filter_group = group
        self._set_active_right_panel_preview_only("inspector")
        self._refresh_inspector_fields()
        label = str(card.get("code") or card.get("description") or uid).strip()
        self._set_selection_status(f"Card selecionado no Preview: {label}")

    def _select_preview_group(
        self,
        group: tuple[str, str, str],
        panel: str,
        focus: str,
        message: str,
    ) -> None:
        self._selected_uid = None
        self._active_filter_group = group
        self.workspace.settings["preview_focus_panel"] = panel
        self.workspace.settings["preview_focus_section"] = focus
        self._set_active_right_panel_preview_only(panel)
        self._refresh_inspector_fields()
        self._set_selection_status(message)
        if panel == "composer":
            self._scroll_composer_to_focus(focus)

    def _sync_tree_selection(
        self,
        group: tuple[str, str, str],
        uid: str | None = None,
    ) -> None:
        if hasattr(self, "search_input"):
            previous = self.search_input.blockSignals(True)
            self.search_input.setText("")
            self.search_input.blockSignals(previous)
        self._populate_tree("")
        item = self._find_tree_product_item(uid) if uid else None
        if item is None and any(group):
            item = self._find_tree_group_item(group)
        if item is None:
            return
        parent = item.parent()
        while parent:
            parent.setExpanded(True)
            parent = parent.parent()
        self.tree.setCurrentItem(item)
        self.tree.scrollToItem(item, QAbstractItemView.ScrollHint.PositionAtCenter)

    def _find_tree_group_item(self, group: tuple[str, str, str]) -> QTreeWidgetItem | None:
        target = self._coerce_group(group)
        best: QTreeWidgetItem | None = None
        best_score = -1

        def score(candidate: tuple[str, str, str]) -> int:
            value = 0
            for wanted, current in zip(target, candidate):
                if wanted and wanted == current:
                    value += 1
                elif wanted:
                    return -1
            return value

        def walk(item: QTreeWidgetItem) -> None:
            nonlocal best, best_score
            candidate = item.data(0, Qt.ItemDataRole.UserRole + 1)
            if candidate:
                current_score = score(self._coerce_group(candidate))
                if current_score > best_score:
                    best = item
                    best_score = current_score
            for index in range(item.childCount()):
                walk(item.child(index))

        for index in range(self.tree.topLevelItemCount()):
            walk(self.tree.topLevelItem(index))
        return best

    def _scroll_composer_to_focus(self, focus: str) -> None:
        def apply_scroll() -> None:
            if not hasattr(self, "composer_scroll"):
                return
            if focus in {"brand", "vehicle"}:
                self._set_composer_active_section("images")
            target_name = "composer_brand_logo_drop" if focus == "brand" else "composer_vehicle_image_drop" if focus == "vehicle" else ""
            target = getattr(self, target_name, None) if target_name else None
            if target is not None:
                self.composer_scroll.ensureWidgetVisible(target, 0, 16)
                target.setFocus(Qt.FocusReason.OtherFocusReason)
                return
            bar = self.composer_scroll.verticalScrollBar()
            ratio = 0.33 if focus == "brand" else 0.48 if focus == "vehicle" else 0.0
            bar.setValue(int(bar.maximum() * ratio))

        QTimer.singleShot(0, apply_scroll)

    def _set_selection_status(self, message: str) -> None:
        clean = self._panel_clean_text(message)
        if hasattr(self, "composer_status"):
            self.composer_status.setText(clean)
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText(clean)

    def _selected_card(self) -> dict | None:
        if not self._selected_uid: return None
        for card in self._all_cards:
            if str(card.get("__uid")) == self._selected_uid: return card
        return None

    def _select_card(self, uid: str, scroll_to: bool = False) -> None:
        self._selected_uid = uid
        self._refresh_inspector_fields()

    def _move_card_to_group(self, uid: str, automaker: str, vehicle: str, category: str) -> None:
        card = self._selected_card() if self._selected_uid == uid else next((c for c in self._all_cards if str(c.get("__uid")) == uid), None)
        if not card: return
        targets = []
        if card.get("__merged") and card.get("__source_uids"):
            source_uids = set(card.get("__source_uids") or [])
            targets = [c for c in self._all_cards if str(c.get("__uid")) in source_uids]
        if not targets:
            targets = [card]
        self._apply_destination_to_cards(targets, automaker, vehicle, category)
        self._selected_uid = uid
        self._after_catalog_mutation("Produto movido")
        self._navigate_preview_to_library_item(uid=uid, group=(automaker, vehicle, category))

    def _handle_library_drop(
        self,
        kind: str,
        uid: str,
        source_automaker: str,
        source_vehicle: str,
        source_category: str,
        target_automaker: str,
        target_vehicle: str,
        target_category: str,
    ) -> None:
        if kind == "product" and uid:
            self._move_card_to_group(
                uid,
                target_automaker or source_automaker,
                target_vehicle or source_vehicle,
                target_category or source_category,
            )
            return
        if kind == "category":
            cards = self._cards_for_group(source_automaker, source_vehicle, source_category)
            if not cards:
                return
            final_automaker = target_automaker or source_automaker
            final_vehicle = target_vehicle or source_vehicle
            final_category = target_category or source_category
            self._apply_destination_to_cards(cards, final_automaker, final_vehicle, final_category)
            self._after_catalog_mutation(f"{len(cards)} produtos movidos")
            self._navigate_preview_to_library_item(group=(final_automaker, final_vehicle, final_category))
            return
        if kind == "vehicle":
            cards = self._cards_for_group(source_automaker, source_vehicle, "")
            if not cards:
                return
            final_automaker = target_automaker or source_automaker
            final_vehicle = target_vehicle or source_vehicle
            self._apply_destination_to_cards(cards, final_automaker, final_vehicle, "")
            self._after_catalog_mutation(f"{len(cards)} produtos movidos")
            self._navigate_preview_to_library_item(group=(final_automaker, final_vehicle, ""))

    def _apply_destination_to_cards(
        self,
        cards: list[dict],
        automaker: str,
        vehicle: str,
        category: str,
    ) -> None:
        clean_automaker = self._normalize_automaker(automaker) if automaker else ""
        clean_vehicle = self._raw_vehicle_name(vehicle)
        clean_category = str(category or "").strip()
        clean_year = self._year_group_from_display_vehicle(vehicle)
        uses_year_groups = self._uses_year_grouping()
        for target in cards:
            if clean_automaker:
                target["automaker"] = clean_automaker
            if clean_vehicle:
                target["vehicle"] = clean_vehicle
            if clean_category:
                target["category"] = clean_category
            if uses_year_groups:
                if clean_year:
                    target["year_group"] = clean_year
                elif clean_vehicle and "year_group" in target:
                    target.pop("year_group", None)

    @classmethod
    def _year_group_from_display_vehicle(cls, vehicle: str) -> str:
        text = str(vehicle or "").strip()
        if not text:
            return ""
        match = re.search(
            r"(ano\s+n[aã]o\s+informado|ano\s+nao\s+informado|(?:19|20)\d{2}(?:\s*A\s*(?:19|20)\d{2})?)\s*$",
            text,
            re.IGNORECASE,
        )
        if not match:
            return ""
        return cls._normalize_year_group(match.group(1))

    @staticmethod
    def _raw_vehicle_name(vehicle: str) -> str:
        text = str(vehicle or "").strip()
        if not text:
            return ""
        def clean_head(value: str) -> str:
            return re.sub(r"\s*(?:[^\w\s]+|\?+)\s*$", "", value).strip()
        year_tail = r"(?:ano\s+n[aã]o\s+informado|ano\s+nao\s+informado|(?:19|20)\d{2}(?:\s*A\s*(?:19|20)\d{2})?)"
        match = re.match(rf"^(.*?)\s*(?:•|â€¢|Ã¢â‚¬Â¢|-|–|—)\s*{year_tail}\s*$", text, re.IGNORECASE)
        if match:
            return clean_head(match.group(1))
        match = re.match(rf"^(.*?)\s+{year_tail}\s*$", text, re.IGNORECASE)
        if match:
            return clean_head(match.group(1))
        match = re.match(r"^(.*?)\s+-\s+((?:19|20)\d{2}|ano|informado).*$", text, re.IGNORECASE)
        if match:
            return clean_head(match.group(1))
        match = re.match(r"^(.*?)\s+\S+\s+((?:19|20)\d{2}|ano|informado).*$", text, re.IGNORECASE)
        if match:
            return clean_head(match.group(1))
        for separator in (" â€¢ ", " - "):
            if separator not in text:
                continue
            head, tail = text.rsplit(separator, 1)
            if re.search(r"(?:19|20)\d{2}|ano|informado", tail, re.IGNORECASE):
                return clean_head(head)
        return text


    @staticmethod
    def _asset_key(*parts: str) -> str:
        return "||".join(str(part or "").strip().upper() for part in parts)

    def _media_assets_dir(self) -> Path:
        folder = self.project_path.parent / "assets" / "catalog_media"
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _safe_asset_name(self, value: str) -> str:
        return re.sub(r"[^A-Za-z0-9_-]+", "_", str(value or "").strip()).strip("_") or "asset"

    def _copy_media_asset(self, source_path: str, prefix: str) -> str:
        source = Path(source_path)
        if not source.is_file():
            return ""
        suffix = source.suffix.lower() or ".png"
        target = self._media_assets_dir() / f"{self._safe_asset_name(prefix)}{suffix}"
        if source.resolve() != target.resolve():
            shutil.copy2(source, target)
        return str(target)

    def _vehicle_image_for(self, automaker: str, vehicle: str) -> str:
        images = self.workspace.settings.setdefault("vehicle_images", {})
        if not isinstance(images, dict):
            images = {}
            self.workspace.settings["vehicle_images"] = images
        path = str(images.get(self._asset_key(automaker, vehicle)) or "").strip()
        return path if path and Path(path).is_file() else ""

    def _brand_logo_for(self, automaker: str) -> str:
        logos = self.workspace.settings.setdefault("brand_logos", {})
        if not isinstance(logos, dict):
            logos = {}
            self.workspace.settings["brand_logos"] = logos
        path = str(logos.get(str(automaker or "").strip().upper()) or "").strip()
        return path if path and Path(path).is_file() else ""

    def _asset_status_label(self, label: str, name: str, path: str) -> QLabel:
        image_name = Path(path).name if path else "sem imagem personalizada"
        text = f"{label}: {name} - Imagem atual: {image_name}"
        tooltip = str(path or image_name)
        return self._panel_label(text, tooltip=tooltip)

    def _pick_vehicle_image(self, automaker: str, vehicle: str) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            f"Inserir foto do veículo {vehicle}",
            "",
            "Imagens (*.jpg *.jpeg *.png *.webp *.jfif *.bmp)",
        )
        if not path:
            return
        self._set_vehicle_image_from_path(automaker, vehicle, path)

    def _set_vehicle_image_from_path(self, automaker: str, vehicle: str, source_path: str) -> None:
        if not automaker or not vehicle:
            self._set_side_status("Selecione uma montadora e veiculo antes de importar imagem")
            return
        saved = self._copy_media_asset(source_path, f"vehicle_{automaker}_{vehicle}")
        if not saved:
            QMessageBox.warning(self, "Imagem do veiculo", "Nao foi possivel copiar a imagem selecionada.")
            return
        images = self.workspace.settings.setdefault("vehicle_images", {})
        images[self._asset_key(automaker, vehicle)] = saved
        self._composer_active_section = "images"
        self._after_catalog_mutation(f"Foto do veiculo {vehicle} atualizada")
        self._navigate_preview_to_library_item(group=(automaker, vehicle, ""))

    def _remove_vehicle_image(self, automaker: str, vehicle: str) -> None:
        images = self.workspace.settings.setdefault("vehicle_images", {})
        images.pop(self._asset_key(automaker, vehicle), None)
        self._after_catalog_mutation(f"Foto do veículo {vehicle} removida")
        self._navigate_preview_to_library_item(group=(automaker, vehicle, ""))

    def _pick_brand_logo(self, automaker: str) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            f"Importar logo da marca {automaker}",
            "",
            "Imagens (*.jpg *.jpeg *.png *.webp *.jfif *.bmp)",
        )
        if not path:
            return
        self._set_brand_logo_from_path(automaker, path)

    def _set_brand_logo_from_path(self, automaker: str, source_path: str) -> None:
        if not automaker:
            self._set_side_status("Selecione uma marca antes de importar logo")
            return
        saved = self._copy_media_asset(source_path, f"brand_{automaker}")
        if not saved:
            QMessageBox.warning(self, "Logo da marca", "Nao foi possivel copiar o logo selecionado.")
            return
        logos = self.workspace.settings.setdefault("brand_logos", {})
        logos[str(automaker or "").strip().upper()] = saved
        self._composer_active_section = "images"
        self._after_catalog_mutation(f"Logo da marca {automaker} atualizado")
        self._navigate_preview_to_library_item(group=(automaker, "", ""))

    def _remove_brand_logo(self, automaker: str) -> None:
        logos = self.workspace.settings.setdefault("brand_logos", {})
        logos.pop(str(automaker or "").strip().upper(), None)
        self._after_catalog_mutation(f"Logo da marca {automaker} removido")
        self._navigate_preview_to_library_item(group=(automaker, "", ""))

    def _generate_brand_logo(self, automaker: str, silent: bool = False) -> None:
        brand = str(automaker or "MARCA").strip().upper()
        if not silent:
            self._copy_text_to_clipboard(
                self._brand_prompt_for(brand),
                "Geração interna desativada. Prompt da marca copiado.",
            )




    def _brand_names_from_catalog(self) -> list[str]:
        brands = {
            str(card.get("automaker") or card.get("brand") or "").strip().upper()
            for card in self._all_cards
            if str(card.get("automaker") or card.get("brand") or "").strip()
        }
        return sorted(brands)

    def _brand_prompt_for(self, automaker: str) -> str:
        key = str(automaker or "").strip().upper()
        prompts = self.workspace.settings.setdefault("brand_logo_prompts", {})
        if not isinstance(prompts, dict):
            prompts = {}
            self.workspace.settings["brand_logo_prompts"] = prompts
        if key not in prompts:
            prompts[key] = AiVisualPromptBuilder.build_brand_logo_prompt(key)
        return str(prompts[key])

    def _vehicle_prompt_for(self, automaker: str, vehicle: str, year_group: str | None = None) -> str:
        raw_vehicle = self._raw_vehicle_name(vehicle)
        prompt_year = self._normalize_year_group(year_group) or self._year_group_from_display_vehicle(vehicle)
        key = self._vehicle_prompt_key(automaker, raw_vehicle, prompt_year)
        prompts = self.workspace.settings.setdefault("vehicle_prompts", {})
        if not isinstance(prompts, dict):
            prompts = {}
            self.workspace.settings["vehicle_prompts"] = prompts
        if key not in prompts:
            prompts[key] = AiVisualPromptBuilder.build_vehicle_prompt(automaker, raw_vehicle, year_group=prompt_year)
        return str(prompts[key])

    def _vehicle_prompt_key(self, automaker: str, vehicle: str, year_group: str | None = None) -> str:
        base_key = self._asset_key(automaker, vehicle)
        clean_year = self._normalize_year_group(year_group)
        if clean_year and not re.search(r"ano\s+n[aÃ£]o\s+informado|ano\s+nao\s+informado", clean_year, re.IGNORECASE):
            return self._asset_key(automaker, vehicle, clean_year)
        return base_key

    def _copy_text_to_clipboard(self, text: str, status: str) -> None:
        QApplication.clipboard().setText(str(text or ""))
        self._set_side_status(status)

    def _copy_all_brand_prompts(self) -> None:
        rows = [self._brand_prompt_for(brand) for brand in self._brand_names_from_catalog()]
        if not rows:
            QMessageBox.information(self, "Prompts de marcas", "Nenhuma marca encontrada no catálogo.")
            return
        self._copy_text_to_clipboard("\n\n".join(rows), f"{len(rows)} prompts de marcas copiados")

    def _edit_brand_prompt(self, automaker: str) -> None:
        key = str(automaker or "").strip().upper()
        current = self._brand_prompt_for(key)
        text, ok = QInputDialog.getMultiLineText(self, "Prompt marca", f"Prompt para {key}", current)
        if not ok:
            return
        prompts = self.workspace.settings.setdefault("brand_logo_prompts", {})
        prompts[key] = str(text or "").strip()
        self._after_catalog_mutation(f"Prompt da marca {key} atualizado")
        self._render_inspector()

    def _edit_vehicle_prompt(self, automaker: str, vehicle: str, year_group: str | None = None) -> None:
        raw_vehicle = self._raw_vehicle_name(vehicle)
        prompt_year = self._normalize_year_group(year_group) or self._year_group_from_display_vehicle(vehicle)
        key = self._vehicle_prompt_key(automaker, raw_vehicle, prompt_year)
        current = self._vehicle_prompt_for(automaker, raw_vehicle, prompt_year)
        prompt_label = " ".join(part for part in [automaker, raw_vehicle, prompt_year] if part)
        text, ok = QInputDialog.getMultiLineText(self, "Prompt veículo", f"Prompt para {prompt_label}", current)
        if not ok:
            return
        prompts = self.workspace.settings.setdefault("vehicle_prompts", {})
        prompts[key] = str(text or "").strip()
        self._after_catalog_mutation(f"Prompt do veículo {raw_vehicle} atualizado")
        self._render_inspector()

    def _generate_all_brand_logos(self) -> None:
        self._copy_all_brand_prompts()
        QMessageBox.information(
            self,
            "Prompts de marcas",
            "Geração interna desativada. Use os prompts em uma IA externa e importe os logos validados.",
        )

    def _disabled_vehicle_image_generation(self, automaker: str, vehicle: str) -> None:
        self._copy_text_to_clipboard(
            self._vehicle_prompt_for(automaker, vehicle),
            "Geração interna desativada. Prompt do veículo copiado.",
        )

    @staticmethod
    def _hex_to_rgba(color: str, alpha: int) -> tuple[int, int, int, int]:
        value = str(color or "#0A84FF").strip().lstrip("#")
        if len(value) != 6:
            value = "0A84FF"
        try:
            return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16), int(alpha))
        except Exception:
            return (10, 132, 255, int(alpha))

    def _set_pdf_theme(self) -> None:
        theme_name = self.pdf_theme_combo.currentData() if hasattr(self, "pdf_theme_combo") else DESIGN_REGISTRY.DEFAULT_PDF_THEME
        self.workspace.settings["pdf_theme"] = DESIGN_REGISTRY.resolve_pdf_theme_name(theme_name)
        self._preview_service.invalidate()
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText("✓ Tema do PDF aplicado")
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._schedule_preview_refresh(delay=80)

    def _set_client_theme(self) -> None:
        theme_name = self.theme_combo.currentData() if hasattr(self, "theme_combo") else DESIGN_REGISTRY.DEFAULT_CLIENT_THEME
        self.workspace.settings["client_theme"] = DESIGN_REGISTRY.get_client_theme(theme_name).name
        profile = DESIGN_REGISTRY.get_client_theme(self.workspace.settings["client_theme"])
        self.workspace.settings["client_primary_color"] = profile.primary
        self.workspace.settings["client_secondary_color"] = profile.secondary
        self.workspace.settings["client_header_text"] = profile.header_text
        self.workspace.settings["client_footer_text"] = profile.footer_text
        client_name = self.workspace.settings.get("client_name") or self.workspace.project.client_name or self.workspace.project.name
        self.workspace.settings["pdf_header_brand"] = client_name
        self.workspace.settings.setdefault("pdf_header_left", client_name)
        if not self.workspace.settings.get("pdf_footer_left"):
            self.workspace.settings["pdf_footer_left"] = profile.footer_text
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText("✓ Tema do cliente aplicado")
        self._preview_service.invalidate()
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._render_inspector()
        self._schedule_preview_refresh(delay=80)

    def _pick_cover_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Importar capa personalizada", "", "Arquivos de capa (*.jpg *.jpeg *.png *.webp *.jfif *.bmp *.pdf)")
        if not path:
            return
        self.workspace.settings["cover_custom_path"] = path
        self.workspace.settings["pdf_include_cover"] = True
        self._preview_service.invalidate()
        if hasattr(self, "cover_checkbox"):
            self.cover_checkbox.setChecked(True)
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText("✓ Capa importada aplicada no preview")
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._render_inspector()
        self._schedule_preview_refresh(delay=80)

    def _clear_cover_file(self) -> None:
        self.workspace.settings["cover_custom_path"] = ""
        self._preview_service.invalidate()
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText("✓ Capa automática ativada")
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._render_inspector()
        self._schedule_preview_refresh(delay=80)

    def _pick_institutional_file(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Importar páginas institucionais", "", "Arquivos institucionais (*.jpg *.jpeg *.png *.webp *.jfif *.bmp *.pdf)")
        if not paths:
            return
        current = list(self.workspace.settings.get("institutional_custom_paths") or [])
        legacy = str(self.workspace.settings.get("institutional_custom_path") or "").strip()
        if legacy and legacy not in current:
            current.append(legacy)
        for path in paths:
            if path and path not in current:
                current.append(path)
        self.workspace.settings["institutional_custom_paths"] = current
        self.workspace.settings["institutional_custom_path"] = current[0] if current else ""
        self.workspace.settings["pdf_include_institutional"] = True
        self._preview_service.invalidate()
        if hasattr(self, "institutional_checkbox"):
            self.institutional_checkbox.setChecked(True)
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText(f"✓ {len(paths)} institucional(is) importado(s)")
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._render_inspector()
        self._schedule_preview_refresh(delay=80)

    def _clear_institutional_file(self) -> None:
        self.workspace.settings["institutional_custom_path"] = ""
        self.workspace.settings["institutional_custom_paths"] = []
        self._preview_service.invalidate()
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText("✓ Institucional automático ativado")
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._render_inspector()
        self._schedule_preview_refresh(delay=80)

    def _toggle_brand_page(self, enabled: bool) -> None:
        self.workspace.settings["institutional_auto_brand_page"] = bool(enabled)
        self.workspace.settings["pdf_include_institutional"] = True
        self._preview_service.invalidate()
        if hasattr(self, "institutional_checkbox"):
            self.institutional_checkbox.setChecked(True)
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText("✓ Página automática de marcas atualizada")
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._render_inspector()
        self._schedule_preview_refresh(delay=80)

    def _open_catalog_composer(self) -> None:
        """Show the Composer side panel."""
        self._set_active_right_panel("composer")

    @Slot(str)
    def _on_catalog_composition_profile_changed(self, profile_id: str) -> None:
        self.workspace.settings["pdf_composition_profile_id"] = profile_id
        self._preview_service.invalidate()
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText(f"✓ Composição aplicada automaticamente: {profile_id}")
        self._schedule_preview_refresh(delay=250)

    @Slot(str)
    def _on_catalog_composition_profile_applied(self, profile_id: str) -> None:
        self._on_catalog_composition_profile_changed(profile_id)
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText(f"✓ Perfil de catálogo aplicado: {profile_id}")

    def _open_visual_editor(self) -> None:
        """Open unified manual visual editor for every product.

        BUILD V6.1: replaces the old split IA/Web + Visual IA flow with a
        single no-cost workflow: copy prompt, search externally, import or
        replace image manually.
        """
        if not self._all_cards:
            QMessageBox.information(self, "Editor Visual", "Nenhum produto disponível no catálogo.")
            return
        dialog = VisualEditorDialog(
            cards=self._all_cards,
            project_dir=self.project_path.parent,
            initial_uid=self._selected_uid,
            parent=self,
        )
        dialog.image_applied.connect(self._on_visual_editor_image_applied)
        dialog.image_removed.connect(self._on_visual_editor_image_removed)
        dialog.selected_requested.connect(lambda uid: self.select_product_by_uid(uid))
        dialog.exec()
        self.refresh_after_external_update(light=True)

    @Slot(str, str)
    def _on_visual_editor_image_applied(self, uid: str, image_path: str) -> None:
        if uid:
            self._selected_uid = uid
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        if hasattr(self, "inspector_status"):
            suffix = Path(image_path).name if image_path else "imagem atualizada"
            self.inspector_status.setText(f"Editor Visual salvo: {suffix}")

    @Slot(str)
    def _on_visual_editor_image_removed(self, uid: str) -> None:
        if uid:
            self._selected_uid = uid
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText("Editor Visual salvo.")

    def _generate_missing_image_search_report(self) -> None:
        """Open the assisted workflow and create portable HTML/CSV reports."""
        export_dir = self.project_path.parent / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        safe_name = re.sub(r"[^A-Za-z0-9_-]+", "_", self.workspace.project.name).strip("_") or "catalogo"
        csv_report = export_dir / f"{safe_name}_imagens_faltantes_web.csv"
        html_report = export_dir / f"{safe_name}_ASSISTENTE_IMAGENS_FALTANTES.html"
        rows = []
        for card in self._all_cards:
            image_path = str(card.get("image_path") or "").strip()
            if image_path and Path(image_path).exists():
                continue
            code = str(card.get("code") or "").strip()
            manufacturer = str(card.get("manufacturer_code") or "").strip()
            description = str(card.get("description") or "").strip()
            brand = str(card.get("brand") or "").strip()
            automaker = str(card.get("automaker") or "").strip()
            vehicle = str(card.get("vehicle") or "").strip()
            category = str(card.get("category") or "").strip()
            application = " / ".join(p for p in [vehicle, category] if p)
            color = self._extract_product_color(description)
            query_parts = [p for p in [manufacturer, code, description, application, brand, automaker, "autopeça"] if p]
            query = " ".join(query_parts)[:260]
            prompt_ia = self._build_image_prompt(description, application, automaker, brand, color, manufacturer, code)
            rows.append({
                "codigo_interno": code,
                "codigo_fabricante": manufacturer,
                "descricao": description,
                "marca": brand,
                "montadora": automaker,
                "aplicacao": application,
                "cor": color,
                "query": query,
                "prompt_ia": prompt_ia,
                "google_imagens": "https://www.google.com/search?tbm=isch&q=" + quote_plus(query),
                "mercado_livre": "https://lista.mercadolivre.com.br/" + quote_plus(query),
                "ia_chatgpt": "https://chatgpt.com/?q=" + quote_plus(prompt_ia),
                "ia_gemini": "https://gemini.google.com/app?q=" + quote_plus(prompt_ia),
                "ia_ideogram": "https://ideogram.ai/t/explore?prompt=" + quote_plus(prompt_ia),
                "ia_flux": "https://fal.ai/models/fal-ai/flux/dev?prompt=" + quote_plus(prompt_ia),
                "card": card,
            })
        report_fields = [
            "codigo_interno",
            "codigo_fabricante",
            "descricao",
            "marca",
            "montadora",
            "aplicacao",
            "cor",
            "query",
            "prompt_ia",
            "google_imagens",
            "mercado_livre",
            "ia_chatgpt",
            "ia_gemini",
            "ia_ideogram",
            "ia_flux",
        ]
        with csv_report.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=report_fields)
            writer.writeheader()
            writer.writerows([{key: row.get(key, "") for key in report_fields} for row in rows])
        if rows:
            cards_html = []
            for idx, row in enumerate(rows[:500], start=1):
                title = html.escape(row["codigo_interno"] or row["codigo_fabricante"] or f"Item {idx}")
                desc = html.escape(row["descricao"])
                fab = html.escape(row["codigo_fabricante"])
                brand = html.escape(row["marca"])
                prompt = html.escape(row["prompt_ia"])
                cards_html.append(
                    '<article class="card">'
                    f'<div class="n">{idx:03d}</div>'
                    f'<h2>{title}</h2>'
                    f'<p>{desc}</p>'
                    f'<small>Fab: {fab} • Marca: {brand}</small>'
                    f'<textarea readonly>{prompt}</textarea>'
                    '<div class="actions">'
                    f'<a href="{row["google_imagens"]}" target="_blank">Google Imagens</a>'
                    f'<a href="{row["mercado_livre"]}" target="_blank">Mercado Livre</a>'
                    f'<a class="ia" href="{row["ia_chatgpt"]}" target="_blank">ChatGPT</a>'
                    f'<a class="ia" href="{row["ia_gemini"]}" target="_blank">Gemini</a>'
                    f'<a class="ia" href="{row["ia_ideogram"]}" target="_blank">Ideogram</a>'
                    f'<a class="ia" href="{row["ia_flux"]}" target="_blank">Flux</a>'
                    '</div></article>'
                )
            html_doc = f"""<!doctype html>
<html lang=\"pt-br\"><head><meta charset=\"utf-8\"><title>AXION - Buscar imagens faltantes</title>
<style>
body{{margin:0;background:#000;color:#F5F5F5;font-family:Inter,Arial,Helvetica,sans-serif}}header{{position:sticky;top:0;background:#000;border-bottom:1px solid #0A84FF;padding:22px 34px;z-index:2}}h1{{margin:0;font-size:24px;letter-spacing:.08em}}.sub{{color:#F5F5F5;margin-top:6px}}main{{padding:24px 34px;display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:16px}}.card{{background:#080808;border:1px solid #202020;border-radius:8px;padding:18px;box-shadow:0 10px 30px #0006}}.n{{color:#0A84FF;font-weight:700}}h2{{font-size:18px;margin:8px 0;color:#fff}}p{{color:#D9D9D9;min-height:54px;font-size:13px;line-height:1.35}}small{{color:#A1A1AA}}textarea{{box-sizing:border-box;width:100%;min-height:112px;margin-top:12px;background:#000;color:#F5F5F5;border:1px solid #202020;border-radius:8px;padding:10px;font-size:12px;line-height:1.35}}.actions{{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px}}a{{background:#0A84FF;color:#fff;text-decoration:none;border-radius:8px;padding:9px 12px;font-weight:700;font-size:12px}}.warn{{background:#080808;border:1px solid #202020;border-radius:8px;padding:14px 18px;margin-top:14px;color:#F5F5F5}}</style>
</head><body><header><h1>AXION - BUSCAR IMAGENS FALTANTES</h1><div class=\"sub\">{len(rows)} produtos sem imagem - valide o resultado e importe a imagem pelo assistente dentro do AXION.</div><div class=\"warn\">O AXION nao faz scraping nem baixa imagens sem revisao. As buscas usam codigo fabricante, codigo interno e descricao para reduzir erros de associacao.</div></header><main>{''.join(cards_html)}</main></body></html>"""
            html_report.write_text(html_doc, encoding="utf-8")
            msg = f"{len(rows)} imagens faltantes encontradas. Abrindo assistente de recuperacao..."
            if hasattr(self, "inspector_status"):
                self.inspector_status.setText(msg)
            dialog = MissingImageRecoveryDialog(
                entries=rows,
                project_dir=self.project_path.parent,
                html_report=html_report,
                csv_report=csv_report,
                parent=self,
            )
            dialog.image_applied.connect(self._on_recovery_image_applied)
            dialog.exec()
            self.refresh_after_external_update(light=True)
            pending = max(0, len(rows) - dialog.applied_count)
            msg = f"{dialog.applied_count} imagens aplicadas. {pending} imagens ainda pendentes."
        else:
            msg = "Nenhuma imagem faltante encontrada."
            QMessageBox.information(self, "Recuperacao de imagens", msg)
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText(msg)

    def _on_recovery_image_applied(self, uid: str, image_path: str) -> None:
        card = next((item for item in self._all_cards if str(item.get("__uid")) == uid), None)
        code = str((card or {}).get("code") or "produto")
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._schedule_preview_refresh(delay=80)
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText(f"Imagem aplicada ao produto {code}")

    def _generate_selected_ai_visual(self) -> None:
        card = self._selected_card()
        if not card:
            QMessageBox.information(self, "Visual IA", "Selecione um produto no catálogo antes de gerar o visual IA.")
            return

        current_image = Path(str(card.get("image_path") or ""))
        reference = current_image if current_image.exists() else None
        code = str(card.get("code") or card.get("manufacturer_code") or "produto")
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText(f"Gerando Visual IA para {code}...")

        task = _AiVisualTask(card=card, project_dir=self.project_path.parent, reference_image=reference)
        task.signals.ready.connect(self._on_ai_visual_ready)
        task.signals.failed.connect(self._on_ai_visual_failed)
        self._ai_visual_pool.start(task)

    @Slot(str, str)
    def _on_ai_visual_ready(self, image_path: str, prompt: str) -> None:
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._preview_service.invalidate()
        self._schedule_preview_refresh(delay=80)
        self._refresh_inspector_fields()
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText(f"Visual IA salvo: {Path(image_path).name}")

    @Slot(str)
    def _on_ai_visual_failed(self, message: str) -> None:
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText("Falha ao gerar Visual IA")
        QMessageBox.warning(self, "Visual IA", message)

    def dragEnterEvent(self, event) -> None:
        if self._selected_card() and self._first_dropped_image(event.mimeData()):
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:
        if self._selected_card() and self._first_dropped_image(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:
        card = self._selected_card()
        image_path = self._first_dropped_image(event.mimeData())
        if not card or not image_path:
            event.ignore()
            return
        try:
            destination = self._image_engine.import_for_card(Path(image_path), self.project_path.parent, card)
        except Exception as exc:
            QMessageBox.critical(self, "Imagem nao aplicada", str(exc))
            event.ignore()
            return
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._schedule_preview_refresh(delay=80)
        self._refresh_inspector_fields()
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText(f"Imagem aplicada: {destination.name}")
        event.acceptProposedAction()

    @staticmethod
    def _first_dropped_image(mime_data) -> str:
        for url in mime_data.urls():
            if not url.isLocalFile():
                continue
            path = Path(url.toLocalFile())
            if path.suffix.lower() in ImageEngine.EXTENSIONS:
                return str(path)
        return ""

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
    def _build_image_prompt(
        description: str,
        application: str,
        automaker: str,
        brand: str,
        color: str,
        manufacturer: str,
        code: str,
    ) -> str:
        card = {
            "description": description,
            "vehicle": application,
            "automaker": automaker,
            "brand": brand,
            "category": application,
            "manufacturer_code": manufacturer,
            "code": code,
        }
        prompt = AiVisualService().build_prompt_for_card(card, use_existing_image=False)
        if color:
            prompt += f"\nProduct finish/color when applicable: {color}."
        return prompt[:2200]

    def _pick_client_logo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Selecionar logo do cliente", "", "Imagens (*.jpg *.jpeg *.png *.webp *.jfif *.bmp)")
        if not path:
            return
        self.workspace.settings["client_logo_path"] = path
        self._preview_service.invalidate()
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText("✓ Logo do cliente selecionado")
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._render_inspector()
        self._schedule_preview_refresh(delay=80)

    def _clear_client_logo(self) -> None:
        self.workspace.settings["client_logo_path"] = ""
        self._preview_service.invalidate()
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._render_inspector()
        self._schedule_preview_refresh(delay=80)

    def _pick_client_color(self, key: str) -> None:
        current = QColor(str(self.workspace.settings.get(key) or "#0A84FF"))
        color = QColorDialog.getColor(current, self, "Selecionar cor")
        if not color.isValid():
            return
        self.workspace.settings[key] = color.name().upper()
        self._preview_service.invalidate()
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText("✓ Cor atualizada")
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._render_inspector()
        self._schedule_preview_refresh(delay=80)

    @staticmethod
    def _panel_clean_text(text: str) -> str:
        return re.sub(r"\s+", " ", str(text or "").replace("\\n", " ").replace("\n", " ")).strip()

    def _panel_label(self, text: str, object_name: str = "panelText", tooltip: str = "") -> QLabel:
        label = QLabel(self._panel_clean_text(text))
        label.setObjectName(object_name)
        label.setWordWrap(True)
        if tooltip:
            label.setToolTip(self._panel_clean_text(tooltip))
        return label

    def _side_button(self, text: str, object_name: str = "secondaryButton", tooltip: str = "") -> QPushButton:
        button = QPushButton(text)
        button.setObjectName(object_name)
        button.setMinimumHeight(48)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        button.setToolTip(self._panel_clean_text(tooltip or text))
        return button

    @staticmethod
    def _add_button_column(layout: QVBoxLayout, buttons: list[QPushButton]) -> None:
        for button in buttons:
            layout.addWidget(button)

    def _inspector_panel(self) -> QFrame:
        panel = QFrame(); panel.setObjectName("editorSidePanel"); panel.setFixedWidth(RIGHT_PANEL_WIDTH)
        panel.setMinimumWidth(RIGHT_PANEL_WIDTH)
        panel.setMaximumWidth(RIGHT_PANEL_WIDTH)
        outer = QVBoxLayout(panel); outer.setContentsMargins(10,10,10,10); outer.setSpacing(8)
        self.inspector_scroll = QScrollArea(); self.inspector_scroll.setWidgetResizable(True); self.inspector_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.inspector_content = QWidget(); self.inspector_content.setMinimumWidth(RIGHT_PANEL_CONTENT_WIDTH); self.inspector_layout = QVBoxLayout(self.inspector_content); self.inspector_layout.setContentsMargins(12,14,12,14); self.inspector_layout.setSpacing(12)
        self.inspector_scroll.setWidget(self.inspector_content); outer.addWidget(self.inspector_scroll); self._render_inspector(); return panel

    def _add_collapsible_section(self, title: str, opened: bool = True) -> QVBoxLayout:
        box = QFrame(); box.setObjectName("inspectorSection")
        outer = QVBoxLayout(box); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)
        header = QPushButton(("−  " if opened else "+  ") + title)
        header.setObjectName("sectionToggleButton")
        header.setToolTip(title)
        header.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        content = QWidget(); content.setObjectName("inspectorSectionContent")
        layout = QVBoxLayout(content); layout.setContentsMargins(14, 10, 14, 14); layout.setSpacing(9)
        content.setVisible(opened)
        def toggle():
            visible = not content.isVisible()
            self._set_section_content_visible(content, visible)
            header.setText(("−  " if visible else "+  ") + title)
        header.clicked.connect(toggle)
        outer.addWidget(header); outer.addWidget(content)
        self.inspector_layout.addWidget(box)
        return layout

    def _composer_panel(self) -> QFrame:
        panel = QFrame(); panel.setObjectName("editorSidePanel"); panel.setFixedWidth(RIGHT_PANEL_WIDTH)
        panel.setMinimumWidth(RIGHT_PANEL_WIDTH)
        panel.setMaximumWidth(RIGHT_PANEL_WIDTH)
        outer = QVBoxLayout(panel); outer.setContentsMargins(10,10,10,10); outer.setSpacing(8)
        self.composer_fixed_content = QWidget()
        self.composer_fixed_content.setMinimumWidth(RIGHT_PANEL_CONTENT_WIDTH)
        self.composer_fixed_layout = QVBoxLayout(self.composer_fixed_content)
        self.composer_fixed_layout.setContentsMargins(12,14,12,8)
        self.composer_fixed_layout.setSpacing(8)
        outer.addWidget(self.composer_fixed_content, stretch=0)
        self.composer_scroll = QScrollArea(); self.composer_scroll.setWidgetResizable(True); self.composer_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.composer_content = QWidget(); self.composer_content.setMinimumWidth(RIGHT_PANEL_CONTENT_WIDTH); self.composer_layout = QVBoxLayout(self.composer_content); self.composer_layout.setContentsMargins(12,8,12,14); self.composer_layout.setSpacing(12)
        self.composer_scroll.setWidget(self.composer_content); outer.addWidget(self.composer_scroll, stretch=1)
        footer = QFrame(); footer.setObjectName("composerFooter")
        footer_layout = QVBoxLayout(footer); footer_layout.setContentsMargins(0, 8, 0, 0); footer_layout.setSpacing(0)
        self.composer_apply_btn = self._side_button("Aplicar e Atualizar Preview", "primaryButton")
        self.composer_apply_btn.clicked.connect(self._apply_composer_and_update_preview)
        footer_layout.addWidget(self.composer_apply_btn)
        outer.addWidget(footer)
        self._render_composer(); return panel

    def _add_composer_section(self, title: str, opened: bool = True) -> QVBoxLayout:
        box = QFrame(); box.setObjectName("composerSection")
        if not hasattr(self, "_composer_section_boxes"):
            self._composer_section_boxes = []
        self._composer_section_boxes.append(box)
        outer = QVBoxLayout(box); outer.setContentsMargins(12, 12, 12, 12); outer.setSpacing(9)
        open_state = getattr(self, "_composer_section_open_state", {})
        opened = bool(open_state.get(title, opened)) if isinstance(open_state, dict) else bool(opened)
        header = QPushButton(("−  " if opened else "+  ") + title)
        header.setObjectName("sectionToggleButton")
        header.setToolTip(title)
        header.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        content = QWidget(); content.setObjectName("inspectorSectionContent")
        layout = QVBoxLayout(content); layout.setContentsMargins(12, 10, 12, 12); layout.setSpacing(8)
        content.setVisible(opened)
        def toggle():
            visible = not content.isVisible()
            if not hasattr(self, "_composer_section_open_state"):
                self._composer_section_open_state = {}
            self._composer_section_open_state[title] = visible
            self._set_section_content_visible(content, visible)
            header.setText(("−  " if visible else "+  ") + title)
        header.clicked.connect(toggle)
        outer.addWidget(header); outer.addWidget(content)
        self.composer_layout.addWidget(box)
        return layout

    def _add_composer_top_nav(self) -> None:
        nav = QFrame()
        nav.setObjectName("composerTopNav")
        grid = QGridLayout(nav)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        items = [
            ("IDENTIDADE", "identity"),
            ("IMAGENS", "images"),
            ("LAYOUT", "layout"),
            ("COMPONENTES", "components"),
        ]
        self._composer_top_nav_buttons = {}
        for index, (label, key) in enumerate(items):
            button = QPushButton(label)
            button.setObjectName("composerTopNavButton")
            button.setCheckable(True)
            button.setMinimumHeight(34)
            button.setMinimumWidth(112 if label == "COMPONENTES" else 92)
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            button.setToolTip(f"Abrir {label}")
            button.clicked.connect(lambda _checked=False, section_key=key: self._set_composer_active_section(section_key))
            self._composer_top_nav_buttons[key] = button
            grid.addWidget(button, index // 2, index % 2)
        target_layout = getattr(self, "composer_fixed_layout", self.composer_layout)
        target_layout.addWidget(nav)

    def _remember_composer_section(self, key: str, section_layout: QVBoxLayout) -> None:
        content = section_layout.parentWidget()
        box = content.parentWidget() if content is not None else None
        target = box or content
        if target is None:
            return
        if not hasattr(self, "_composer_section_targets"):
            self._composer_section_targets = {}
        self._composer_section_targets.setdefault(key, []).append(target)

    def _set_composer_active_section(self, key: str) -> None:
        self._composer_active_section = key
        self._apply_composer_section_visibility()

    def _apply_composer_section_visibility(self) -> None:
        targets = getattr(self, "_composer_section_targets", {})
        boxes = list(getattr(self, "_composer_section_boxes", []))
        active_key = getattr(self, "_composer_active_section", "identity")
        if active_key not in targets:
            active_key = "identity" if "identity" in targets else next(iter(targets), "")
            self._composer_active_section = active_key
        visible_targets = set(targets.get(active_key, []))
        for box in boxes:
            self._set_widget_visible(box, box in visible_targets, 110)
        for key, button in getattr(self, "_composer_top_nav_buttons", {}).items():
            button.setChecked(key == active_key)

    def _scroll_to_composer_section(self, key: str) -> None:
        self._set_composer_active_section(key)
        targets = getattr(self, "_composer_section_targets", {}).get(key, [])
        if not targets or not hasattr(self, "composer_scroll"):
            return
        self.composer_scroll.ensureWidgetVisible(targets[0], 0, 12)


    def _composer_mini_card(self, title: str, value: str = "", accent: bool = False) -> QFrame:
        card = QFrame()
        card.setObjectName("composerMiniCardAccent" if accent else "composerMiniCard")
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(7)

        title_label = QLabel(self._panel_clean_text(title))
        title_label.setObjectName("composerMiniTitle")
        title_label.setWordWrap(True)
        title_label.setMinimumHeight(16)
        title_label.setStyleSheet("background: transparent; border: none; padding: 0px; margin: 0px;")
        layout.addWidget(title_label)

        if value:
            value_label = QLabel(self._panel_clean_text(value))
            value_label.setObjectName("composerMiniValue")
            value_label.setWordWrap(True)
            value_label.setMinimumHeight(22)
            value_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
            value_label.setStyleSheet("background: transparent; border: none; padding: 0px; margin: 0px;")
            layout.addWidget(value_label)
        return card

    def _composer_control_card(self, title: str, widget: QWidget, value: str = "") -> QFrame:
        card = self._composer_mini_card(title, value)
        card.layout().addWidget(widget)
        return card

    def _status_value_card(self, title: str, value: str) -> QFrame:
        card = QFrame()
        card.setObjectName("assetStatusCard")
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(3)

        title_label = QLabel(self._panel_clean_text(title))
        title_label.setObjectName("assetStatusTitle")
        title_label.setWordWrap(True)
        title_label.setStyleSheet("background: transparent; border: none; padding: 0px; margin: 0px;")
        layout.addWidget(title_label)

        value_label = QLabel(self._panel_clean_text(value))
        value_label.setObjectName("assetStatusValue")
        value_label.setWordWrap(True)
        value_label.setMinimumHeight(22)
        value_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        value_label.setStyleSheet("background: transparent; border: none; padding: 0px; margin: 0px;")
        layout.addWidget(value_label)
        return card

    def _composer_button_row(self, buttons: list[QPushButton], columns: int = 2) -> QGridLayout:
        grid = QGridLayout()
        grid.setContentsMargins(0, 8, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        safe_columns = max(1, columns)
        for index, button in enumerate(buttons):
            button.setMinimumHeight(max(button.minimumHeight(), 48))
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            grid.addWidget(button, index // safe_columns, index % safe_columns)
        return grid

    def _composer_combo(self, items: list[tuple[object, str]], current: object | None = None) -> NoWheelComboBox:
        combo = NoWheelComboBox()
        combo.setObjectName("inspectorCombo")
        for value, label in items:
            combo.addItem(label, value)
        if current is not None:
            index = combo.findData(current)
            if index < 0:
                index = combo.findData(self._appearance_alias_for_combo(current))
            combo.setCurrentIndex(index if index >= 0 else 0)
        return combo

    @staticmethod
    def _appearance_alias_for_combo(value: object) -> str:
        normalized = str(value or "").strip().casefold()
        if normalized in {"", "current_behavior", "editorial", "luxury", "dark", "minimal", "premium", "axion premium"}:
            return "axion_premium"
        return str(value or "")

    def _composer_check(self, text: str, checked: bool, tooltip: str = "") -> QCheckBox:
        check = QCheckBox(text)
        check.setObjectName("inspectorCheck")
        check.setChecked(bool(checked))
        if tooltip:
            check.setToolTip(self._panel_clean_text(tooltip))
        return check

    def _composer_line_field(self, value: object, placeholder: str = "") -> QLineEdit:
        field = QLineEdit()
        field.setObjectName("inspectorField")
        field.setText(str(value or ""))
        field.setCursorPosition(0)
        field.setPlaceholderText(self._panel_clean_text(placeholder))
        return field

    def _composer_context(self) -> tuple[str, str, str]:
        if self._active_filter_group:
            return self._active_filter_group
        card = self._selected_card()
        if card:
            return self._display_group(card)
        if self._all_cards:
            return self._display_group(self._all_cards[0])
        return "", "", ""

    def _image_preview_box(self, path: str, empty_text: str, height: int = 118, on_drop=None) -> QLabel:
        preview = ComposerImageDropLabel() if on_drop else QLabel()
        preview.setObjectName("vehiclePreviewBox")
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview.setWordWrap(True)
        preview.setMinimumHeight(height)
        preview.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        if on_drop:
            preview.image_dropped.connect(on_drop)
            preview.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        preview.setStyleSheet(
            "QLabel#vehiclePreviewBox {"
            "border: 1px solid rgba(10, 132, 255, 0.36);"
            "border-radius: 8px;"
            "padding: 10px;"
            "background: rgba(245, 247, 250, 0.96);"
            "color: #64748B;"
            "}"
        )
        source = Path(path) if path else None
        if source and source.is_file():
            pixmap = QPixmap(str(source))
            if not pixmap.isNull():
                preview.setToolTip(str(source))
                preview.setPixmap(
                    pixmap.scaled(
                        340,
                        height - 18,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
                return preview
        hint = empty_text
        if on_drop:
            hint = f"{empty_text}\nArraste PNG, JPG, JPEG ou WEBP para aplicar."
        preview.setText(self._panel_clean_text(hint))
        preview.setToolTip(self._panel_clean_text(hint))
        return preview

    def _render_composer_legacy_form(self) -> None:
        self._composer_loading = True
        self._clear_layout(self.composer_layout)
        title = QLabel("COMPOSITOR"); title.setObjectName("composerPanelTitle"); self.composer_layout.addWidget(title)
        self.composer_status = self._panel_label("Painel lateral ativo")
        self.composer_layout.addWidget(self.composer_status)

        self._composer_section_targets = {}
        self._composer_section_boxes = []
        self._composer_active_section = getattr(self, "_composer_active_section", "identity")
        self._add_composer_top_nav()

        automaker, vehicle, _category = self._composer_context()
        profile = self._catalog_composer.active_profile

        identity_sec = self._add_composer_section("IDENTIDADE", True)
        self._remember_composer_section("identity", identity_sec)
        self._remember_composer_section("general", identity_sec)
        profile_label = QLabel("Perfil de composição"); profile_label.setObjectName("fieldLabel"); identity_sec.addWidget(profile_label)
        self.composer_profile_combo = NoWheelComboBox(); self.composer_profile_combo.setObjectName("inspectorCombo")
        for item in self._catalog_composer.list_profiles():
            self.composer_profile_combo.addItem(item.name, item.id)
        profile_index = self.composer_profile_combo.findData(profile.id)
        self.composer_profile_combo.setCurrentIndex(profile_index if profile_index >= 0 else 0)
        self.composer_profile_combo.currentIndexChanged.connect(self._set_composer_profile)
        identity_sec.addWidget(self.composer_profile_combo)

        sort_label = QLabel("Organização"); sort_label.setObjectName("fieldLabel"); identity_sec.addWidget(sort_label)
        self.composer_sort_combo = NoWheelComboBox(); self.composer_sort_combo.setObjectName("inspectorCombo")
        for value in ["Alfabética", "Quantidade de produtos", "Quantidade de veículos"]:
            self.composer_sort_combo.addItem(value, value)
        sort_index = self.composer_sort_combo.findData(self.workspace.settings.get("catalog_sort", "Alfabética"))
        self.composer_sort_combo.setCurrentIndex(sort_index if sort_index >= 0 else 0)
        self.composer_sort_combo.currentIndexChanged.connect(self._set_composer_catalog_sort)
        identity_sec.addWidget(self.composer_sort_combo)

        appearance_label = QLabel("Aparência"); appearance_label.setObjectName("fieldLabel"); identity_sec.addWidget(appearance_label)
        self.composer_appearance_combo = NoWheelComboBox(); self.composer_appearance_combo.setObjectName("inspectorCombo")
        for value, label in [
            ("axion_premium", "AXION Premium"),
        ]:
            self.composer_appearance_combo.addItem(label, value)
        appearance_index = self.composer_appearance_combo.findData(self._appearance_alias_for_combo(profile.appearance_profile))
        self.composer_appearance_combo.setCurrentIndex(appearance_index if appearance_index >= 0 else 0)
        self.composer_appearance_combo.currentIndexChanged.connect(self._on_composer_controls_changed)
        identity_sec.addWidget(self.composer_appearance_combo)

        layout_label = QLabel("Layout do catálogo"); layout_label.setObjectName("fieldLabel"); identity_sec.addWidget(layout_label)
        self.composer_layout_combo = NoWheelComboBox(); self.composer_layout_combo.setObjectName("inspectorCombo")
        for value, label in [
            (LayoutStrategy.CURRENT_BEHAVIOR.value, "Atual"),
            (LayoutStrategy.CATEGORY_VEHICLE_PRODUCT_GRID.value, "Categoria + veículo + grid"),
            (LayoutStrategy.PRODUCT_GRID.value, "Grid de produtos"),
            (LayoutStrategy.PRODUCT_LIST.value, "Lista de produtos"),
            (LayoutStrategy.CARDS.value, "Cards"),
        ]:
            self.composer_layout_combo.addItem(label, value)
        layout_index = self.composer_layout_combo.findData(profile.layout_strategy.value)
        self.composer_layout_combo.setCurrentIndex(layout_index if layout_index >= 0 else 0)
        self.composer_layout_combo.currentIndexChanged.connect(self._on_composer_controls_changed)
        identity_sec.addWidget(self.composer_layout_combo)

        group_label = QLabel("Estrutura"); group_label.setObjectName("fieldLabel"); identity_sec.addWidget(group_label)
        self.composer_group_combo = NoWheelComboBox(); self.composer_group_combo.setObjectName("inspectorCombo")
        for value in ["Montadora → Veículo → Categoria", "Montadora → Veículo → Ano → Categoria"]:
            self.composer_group_combo.addItem(value, value)
        group_index = self.composer_group_combo.findData(self.workspace.settings.get("catalog_group", "Montadora → Veículo → Categoria"))
        self.composer_group_combo.setCurrentIndex(group_index if group_index >= 0 else 0)
        self.composer_group_combo.currentIndexChanged.connect(self._set_composer_catalog_group)
        identity_sec.addWidget(self.composer_group_combo)

        brand_sec = self._add_composer_section("IMAGENS DE MARCA", True)
        self._remember_composer_section("images", brand_sec)
        selected_brand = automaker or ""
        brand_sec.addWidget(self._asset_status_label("Marca selecionada", selected_brand or "Nenhuma", self._brand_logo_for(selected_brand) if selected_brand else ""))
        brand_sec.addWidget(self._image_preview_box(self._brand_logo_for(selected_brand) if selected_brand else "", "Logo da marca - sem imagem personalizada", height=104))
        if selected_brand:
            brand_prompt = self._panel_label(
                "Prompt da marca pronto para IA externa.",
                tooltip=self._brand_prompt_for(selected_brand),
            )
            brand_sec.addWidget(brand_prompt)
            import_logo = self._side_button("Importar logo")
            import_logo.clicked.connect(lambda _checked=False, a=selected_brand: self._pick_brand_logo(a))
            remove_logo = self._side_button("Remover logo", "dangerButton")
            remove_logo.clicked.connect(lambda _checked=False, a=selected_brand: self._remove_brand_logo(a))
            copy_prompt = self._side_button("Copiar prompt marca")
            copy_prompt.clicked.connect(lambda _checked=False, a=selected_brand: self._copy_text_to_clipboard(self._brand_prompt_for(a), "Prompt da marca copiado"))
            edit_prompt = self._side_button("Editar prompt marca")
            edit_prompt.clicked.connect(lambda _checked=False, a=selected_brand: self._edit_brand_prompt(a))
            self._add_button_column(brand_sec, [copy_prompt, edit_prompt, import_logo, remove_logo])

        vehicle_sec = self._add_composer_section("IMAGENS DE VEÍCULOS", True)
        self._remember_composer_section("images", vehicle_sec)
        vehicle_sec.addWidget(self._asset_status_label("Veículo selecionado", vehicle or "Nenhum", self._vehicle_image_for(automaker, vehicle) if automaker and vehicle else ""))
        self.composer_use_vehicle_checkbox = QCheckBox("Usar foto do veículo no catálogo")
        self.composer_use_vehicle_checkbox.setObjectName("inspectorCheck")
        self.composer_use_vehicle_checkbox.setChecked(bool(self.workspace.settings.get("pdf_show_vehicle_on_category", True)))
        self.composer_use_vehicle_checkbox.toggled.connect(self._on_composer_controls_changed)
        vehicle_sec.addWidget(self.composer_use_vehicle_checkbox)
        vehicle_path = self._vehicle_image_for(automaker, vehicle) if automaker and vehicle else ""
        vehicle_sec.addWidget(self._image_preview_box(vehicle_path, "Imagem do veículo - sem foto personalizada", height=132))
        if automaker and vehicle:
            vehicle_prompt = self._panel_label(
                "Prompt do veículo pronto para IA externa.",
                tooltip=self._vehicle_prompt_for(automaker, vehicle),
            )
            vehicle_sec.addWidget(vehicle_prompt)
            import_vehicle = self._side_button("Inserir/Trocar imagem", "primaryButton")
            import_vehicle.clicked.connect(lambda _checked=False, a=automaker, v=vehicle: self._pick_vehicle_image(a, v))
            remove_vehicle = self._side_button("Remover imagem", "dangerButton")
            remove_vehicle.clicked.connect(lambda _checked=False, a=automaker, v=vehicle: self._remove_vehicle_image(a, v))
            copy_vehicle_prompt = self._side_button("Copiar prompt veículo")
            copy_vehicle_prompt.clicked.connect(lambda _checked=False, a=automaker, v=vehicle: self._copy_text_to_clipboard(self._vehicle_prompt_for(a, v), "Prompt do veículo copiado"))
            edit_vehicle_prompt = self._side_button("Editar prompt veículo")
            edit_vehicle_prompt.clicked.connect(lambda _checked=False, a=automaker, v=vehicle: self._edit_vehicle_prompt(a, v))
            self._add_button_column(vehicle_sec, [copy_vehicle_prompt, edit_vehicle_prompt, import_vehicle, remove_vehicle])

        advanced_sec = self._add_composer_section("OPÇÕES AVANÇADAS", False)
        self.composer_category_image_combo = NoWheelComboBox(); self.composer_category_image_combo.setObjectName("inspectorCombo")
        for value, label in [
            (ImageStrategy.CURRENT_BEHAVIOR.value, "Categoria: atual"),
            (ImageStrategy.VEHICLE_ONLY.value, "Categoria: veículo"),
            (ImageStrategy.NONE.value, "Categoria: sem imagem"),
        ]:
            self.composer_category_image_combo.addItem(label, value)
        category_index = self.composer_category_image_combo.findData(profile.category_image_strategy.value)
        self.composer_category_image_combo.setCurrentIndex(category_index if category_index >= 0 else 0)
        self.composer_category_image_combo.currentIndexChanged.connect(self._on_composer_controls_changed)
        advanced_sec.addWidget(self.composer_category_image_combo)

        self.composer_product_image_combo = NoWheelComboBox(); self.composer_product_image_combo.setObjectName("inspectorCombo")
        for value, label in [
            (ImageStrategy.CURRENT_BEHAVIOR.value, "Produto: atual"),
            (ImageStrategy.PRODUCT_ONLY.value, "Produto: produto"),
            (ImageStrategy.PRODUCT_WITH_VEHICLE.value, "Produto: produto + veículo"),
            (ImageStrategy.NONE.value, "Produto: sem imagem"),
        ]:
            self.composer_product_image_combo.addItem(label, value)
        product_index = self.composer_product_image_combo.findData(profile.product_image_strategy.value)
        self.composer_product_image_combo.setCurrentIndex(product_index if product_index >= 0 else 0)
        self.composer_product_image_combo.currentIndexChanged.connect(self._on_composer_controls_changed)
        advanced_sec.addWidget(self.composer_product_image_combo)

        self.composer_prompt_combo = NoWheelComboBox(); self.composer_prompt_combo.setObjectName("inspectorCombo")
        for value, label in [
            (PromptProfile.CURRENT_BEHAVIOR.value, "Prompt: atual"),
            (PromptProfile.AUTO_PARTS_CLEAN_CATALOG.value, "Prompt: autopeças"),
            (PromptProfile.AGRICULTURAL.value, "Prompt: agrícola"),
            (PromptProfile.TRUCKS.value, "Prompt: caminhões"),
            (PromptProfile.PREMIUM.value, "Prompt: premium"),
            (PromptProfile.CUSTOM.value, "Prompt: personalizado"),
        ]:
            self.composer_prompt_combo.addItem(label, value)
        prompt_index = self.composer_prompt_combo.findData(profile.prompt_profile.value)
        self.composer_prompt_combo.setCurrentIndex(prompt_index if prompt_index >= 0 else 0)
        self.composer_prompt_combo.currentIndexChanged.connect(self._on_composer_controls_changed)
        advanced_sec.addWidget(self.composer_prompt_combo)

        self._apply_composer_section_visibility()
        self.composer_layout.addStretch()
        self._composer_loading = False

    def _composer_supported_columns(self, strategy: str | None = None) -> set[int]:
        selected = str(strategy or "").strip() or str(
            self._catalog_composer.active_profile.layout_strategy.value
        )
        if selected == LayoutStrategy.PRODUCT_LIST.value:
            return {1}
        if selected == LayoutStrategy.CATEGORY_VEHICLE_PRODUCT_GRID.value:
            return {3, 4}
        if selected in {LayoutStrategy.PRODUCT_GRID.value, LayoutStrategy.CARDS.value}:
            return {3, 4, 5, 8}
        return {3, 4}

    def _apply_composer_column_support(self) -> None:
        if not hasattr(self, "composer_columns_combo"):
            return
        strategy = str(self.composer_layout_combo.currentData() or "")
        supported = self._composer_supported_columns(strategy)
        previous = self.composer_columns_combo.blockSignals(True)
        first_supported_index = -1
        for index in range(self.composer_columns_combo.count()):
            value = int(self.composer_columns_combo.itemData(index) or 0)
            enabled = value in supported
            item = self.composer_columns_combo.model().item(index)
            if item is not None:
                item.setEnabled(enabled)
            if enabled and first_supported_index < 0:
                first_supported_index = index
        current_value = int(self.composer_columns_combo.currentData() or 0)
        if current_value not in supported and first_supported_index >= 0:
            self.composer_columns_combo.setCurrentIndex(first_supported_index)
            self.workspace.settings["preview_columns"] = int(self.composer_columns_combo.currentData())
        self.composer_columns_combo.blockSignals(previous)

    def _set_composer_columns(self) -> None:
        if getattr(self, "_composer_loading", False):
            return
        value = int(self.composer_columns_combo.currentData() or 0)
        if not value:
            return
        if value not in self._composer_supported_columns(str(self.composer_layout_combo.currentData() or "")):
            self._apply_composer_column_support()
            return
        self.workspace.settings["preview_columns"] = value
        self._after_composer_setting_changed(f"Colunas aplicadas: {value}")

    def _set_composer_density(self) -> None:
        if getattr(self, "_composer_loading", False):
            return
        self.workspace.settings["catalog_card_density"] = str(
            self.composer_density_combo.currentData() or "comfortable"
        )
        self._after_composer_setting_changed("Densidade aplicada")

    def _capture_composer_view_state(self) -> dict:
        scroll_value = 0
        if hasattr(self, "composer_scroll"):
            scroll_value = int(self.composer_scroll.verticalScrollBar().value())
        return {
            "active_section": getattr(self, "_composer_active_section", "identity"),
            "scroll_value": scroll_value,
            "section_open_state": dict(getattr(self, "_composer_section_open_state", {}) or {}),
        }

    def _restore_composer_view_state(self, state: dict | None) -> None:
        if not state:
            return
        self._composer_active_section = str(state.get("active_section") or getattr(self, "_composer_active_section", "identity"))
        if isinstance(state.get("section_open_state"), dict):
            self._composer_section_open_state = dict(state["section_open_state"])
        self._apply_composer_section_visibility()

        def restore_scroll() -> None:
            if not hasattr(self, "composer_scroll"):
                return
            bar = self.composer_scroll.verticalScrollBar()
            bar.setValue(min(int(state.get("scroll_value") or 0), bar.maximum()))

        QTimer.singleShot(0, restore_scroll)

    def _render_composer(self) -> None:
        state = self._capture_composer_view_state()
        self._composer_loading = True
        if hasattr(self, "composer_fixed_layout"):
            self._clear_layout(self.composer_fixed_layout)
        self._clear_layout(self.composer_layout)

        title = QLabel("COMPOSITOR")
        title.setObjectName("composerPanelTitle")
        header_layout = getattr(self, "composer_fixed_layout", self.composer_layout)
        header_layout.addWidget(title)
        self.composer_status = self._panel_label("Painel central de composicao do catalogo")
        header_layout.addWidget(self.composer_status)
        self._composer_section_targets = {}
        self._composer_section_boxes = []
        self._composer_active_section = getattr(self, "_composer_active_section", "identity")
        self._add_composer_top_nav()

        automaker, vehicle_display, _category = self._composer_context()
        vehicle = self._raw_vehicle_name(vehicle_display)
        vehicle_year = self._year_group_from_display_vehicle(vehicle_display)
        profile = self._catalog_composer.active_profile
        selected_brand = automaker or ""

        identity_sec = self._add_composer_section("IDENTIDADE", True)
        self._remember_composer_section("identity", identity_sec)
        self._remember_composer_section("general", identity_sec)
        identity_grid = QGridLayout()
        identity_grid.setContentsMargins(0, 0, 0, 0)
        identity_grid.setHorizontalSpacing(8)
        identity_grid.setVerticalSpacing(8)

        self.composer_profile_combo = self._composer_combo(
            [(item.id, item.name) for item in self._catalog_composer.list_profiles()],
            profile.id,
        )
        self.composer_profile_combo.currentIndexChanged.connect(self._set_composer_profile)
        identity_grid.addWidget(self._composer_control_card("Perfil", self.composer_profile_combo), 0, 0)

        company_field = self._composer_line_field(
            self.workspace.settings.get("catalog_company_name", ""),
            "Nome da empresa",
        )
        company_field.textChanged.connect(lambda text: self._update_catalog_field("catalog_company_name", text))
        identity_grid.addWidget(self._composer_control_card("Empresa", company_field), 0, 1)

        catalog_field = self._composer_line_field(
            self.workspace.settings.get("catalog_name", ""),
            "Nome do catalogo",
        )
        catalog_field.textChanged.connect(lambda text: self._update_catalog_field("catalog_name", text))
        identity_grid.addWidget(self._composer_control_card("Catalogo", catalog_field), 1, 0)

        self.composer_appearance_combo = self._composer_combo(
            [
                ("axion_premium", "AXION Premium"),
            ],
            self._appearance_alias_for_combo(profile.appearance_profile),
        )
        self.composer_appearance_combo.currentIndexChanged.connect(self._on_composer_controls_changed)
        identity_grid.addWidget(self._composer_control_card("Aparencia", self.composer_appearance_combo), 1, 1)

        self.composer_sort_combo = self._composer_combo(
            [
                ("Alfabetica", "Alfabetica"),
                ("Quantidade de produtos", "Qtd. produtos"),
                ("Quantidade de veiculos", "Qtd. veiculos"),
            ],
            self.workspace.settings.get("catalog_sort", "Alfabetica"),
        )
        self.composer_sort_combo.currentIndexChanged.connect(self._set_composer_catalog_sort)
        identity_grid.addWidget(self._composer_control_card("Organizacao", self.composer_sort_combo), 2, 0, 1, 2)
        identity_sec.addLayout(identity_grid)

        identity_assets_grid = QGridLayout()
        identity_assets_grid.setContentsMargins(0, 4, 0, 0)
        identity_assets_grid.setHorizontalSpacing(8)
        identity_assets_grid.setVerticalSpacing(8)

        cover_path = str(self.workspace.settings.get("cover_custom_path") or "")
        cover_card = self._composer_mini_card(
            "Capa",
            Path(cover_path).name if cover_path else "Automatica ativa",
            True,
        )
        cover_import = self._side_button("Importar capa", "primaryButton")
        cover_import.clicked.connect(self._pick_cover_file)
        cover_auto = self._side_button("Usar automatica")
        cover_auto.clicked.connect(self._clear_cover_file)
        cover_card.layout().addLayout(self._composer_button_row([cover_import, cover_auto], columns=1))
        identity_assets_grid.addWidget(cover_card, 0, 0, 1, 2)

        institutional_paths = list(self.workspace.settings.get("institutional_custom_paths") or [])
        legacy_institutional_path = str(self.workspace.settings.get("institutional_custom_path") or "").strip()
        if legacy_institutional_path and legacy_institutional_path not in institutional_paths:
            institutional_paths.append(legacy_institutional_path)
        institutional_card = self._composer_mini_card(
            "Institucional",
            f"{len(institutional_paths)} arquivo(s) importado(s)" if institutional_paths else "Automatico ativo",
            True,
        )
        institutional_import = self._side_button("Importar institucional", "primaryButton")
        institutional_import.clicked.connect(self._pick_institutional_file)
        institutional_auto = self._side_button("Usar automatico")
        institutional_auto.clicked.connect(self._clear_institutional_file)
        institutional_card.layout().addLayout(self._composer_button_row([institutional_import, institutional_auto], columns=1))
        identity_assets_grid.addWidget(institutional_card, 1, 0, 1, 2)

        logo_path = str(self.workspace.settings.get("client_logo_path") or "")
        logo_card = self._composer_mini_card(
            "Logo",
            Path(logo_path).name if logo_path else "Nenhuma logo selecionada",
            True,
        )
        logo_import = self._side_button("Importar logo", "primaryButton")
        logo_import.clicked.connect(self._pick_client_logo)
        logo_clear = self._side_button("Limpar logo")
        logo_clear.clicked.connect(self._clear_client_logo)
        logo_card.layout().addLayout(self._composer_button_row([logo_import, logo_clear], columns=2))
        identity_assets_grid.addWidget(logo_card, 2, 0, 1, 2)
        identity_sec.addLayout(identity_assets_grid)

        footer_card = self._composer_mini_card("Rodape", "Texto exibido no rodape institucional e PDF", False)
        footer_field = QTextEdit()
        footer_field.setObjectName("inspectorTextArea")
        footer_field.setMinimumHeight(82)
        footer_field.setMaximumHeight(118)
        footer_field.setPlaceholderText("Ex.: Atendimento via WhatsApp, site, endereço, garantia ou observações comerciais.")
        footer_field.setPlainText(str(self.workspace.settings.get("client_footer_text") or self.workspace.settings.get("pdf_footer_left") or ""))
        footer_field.textChanged.connect(lambda field=footer_field: self._update_pdf_setting("client_footer_text", field.toPlainText()))
        footer_card.layout().addWidget(footer_field)
        footer_auto = self._side_button("Gerar rodape automatico", "primaryButton")
        footer_auto.clicked.connect(lambda _checked=False, field=footer_field: self._generate_composer_footer_text(field))
        footer_clear = self._side_button("Limpar rodape")
        footer_clear.clicked.connect(lambda _checked=False, field=footer_field: self._clear_composer_footer_text(field))
        footer_card.layout().addLayout(self._composer_button_row([footer_auto, footer_clear], columns=2))
        identity_sec.addWidget(footer_card)

        brand_sec = self._add_composer_section("IMAGENS DE MARCA", True)
        self._remember_composer_section("images", brand_sec)
        brand_sec.addWidget(self._composer_mini_card("Marca selecionada", selected_brand or "Nenhuma marca", True))
        brand_logo_path = self._brand_logo_for(selected_brand) if selected_brand else ""
        self.composer_brand_logo_drop = self._image_preview_box(
            brand_logo_path,
            "Logo da marca - importe uma imagem validada",
            height=150,
            on_drop=lambda path, a=selected_brand: self._set_brand_logo_from_path(a, path),
        )
        brand_sec.addWidget(self.composer_brand_logo_drop)
        import_logo = self._side_button("Importar")
        import_logo.clicked.connect(lambda _checked=False, a=selected_brand: self._pick_brand_logo(a))
        change_logo = self._side_button("Trocar")
        change_logo.clicked.connect(lambda _checked=False, a=selected_brand: self._pick_brand_logo(a))
        remove_logo = self._side_button("Remover", "dangerButton")
        remove_logo.clicked.connect(lambda _checked=False, a=selected_brand: self._remove_brand_logo(a))
        copy_brand_prompt = self._side_button("Copiar Prompt")
        copy_brand_prompt.clicked.connect(
            lambda _checked=False, a=selected_brand: self._copy_text_to_clipboard(
                self._brand_prompt_for(a), "Prompt da marca copiado"
            )
        )
        edit_brand_prompt = self._side_button("Editar Prompt")
        edit_brand_prompt.clicked.connect(lambda _checked=False, a=selected_brand: self._edit_brand_prompt(a))
        for button in (import_logo, change_logo, remove_logo, copy_brand_prompt, edit_brand_prompt):
            button.setEnabled(bool(selected_brand))
        brand_sec.addLayout(
            self._composer_button_row(
                [import_logo, change_logo, remove_logo, copy_brand_prompt, edit_brand_prompt],
                columns=2,
            )
        )

        vehicle_sec = self._add_composer_section("IMAGENS DE VEICULOS", True)
        self._remember_composer_section("images", vehicle_sec)
        vehicle_title = f"{selected_brand} {vehicle}".strip() or "Nenhum veiculo"
        vehicle_sec.addWidget(
            self._composer_mini_card(
                "Veiculo selecionado",
                f"{vehicle_title}\n{vehicle_year or 'Ano nao informado'}",
                True,
            )
        )
        vehicle_path = self._vehicle_image_for(automaker, vehicle) if automaker and vehicle else ""
        self.composer_vehicle_image_drop = self._image_preview_box(
            vehicle_path,
            "Imagem do veiculo - use Inserir ou Trocar",
            height=190,
            on_drop=lambda path, a=automaker, v=vehicle: self._set_vehicle_image_from_path(a, v, path),
        )
        vehicle_sec.addWidget(self.composer_vehicle_image_drop)
        insert_vehicle = self._side_button("Inserir", "primaryButton")
        insert_vehicle.clicked.connect(lambda _checked=False, a=automaker, v=vehicle: self._pick_vehicle_image(a, v))
        change_vehicle = self._side_button("Trocar")
        change_vehicle.clicked.connect(lambda _checked=False, a=automaker, v=vehicle: self._pick_vehicle_image(a, v))
        remove_vehicle = self._side_button("Remover", "dangerButton")
        remove_vehicle.clicked.connect(lambda _checked=False, a=automaker, v=vehicle: self._remove_vehicle_image(a, v))
        copy_vehicle_prompt = self._side_button("Copiar Prompt")
        copy_vehicle_prompt.clicked.connect(
            lambda _checked=False, a=automaker, v=vehicle, y=vehicle_year: self._copy_text_to_clipboard(
                self._vehicle_prompt_for(a, v, y), "Prompt do veiculo copiado"
            )
        )
        edit_vehicle_prompt = self._side_button("Editar Prompt")
        edit_vehicle_prompt.clicked.connect(lambda _checked=False, a=automaker, v=vehicle, y=vehicle_year: self._edit_vehicle_prompt(a, v, y))
        for button in (insert_vehicle, change_vehicle, remove_vehicle, copy_vehicle_prompt, edit_vehicle_prompt):
            button.setEnabled(bool(automaker and vehicle))
        vehicle_sec.addLayout(
            self._composer_button_row(
                [insert_vehicle, change_vehicle, remove_vehicle, copy_vehicle_prompt, edit_vehicle_prompt],
                columns=2,
            )
        )

        components_sec = self._add_composer_section("COMPONENTES", True)
        self._remember_composer_section("components", components_sec)
        components_grid = QGridLayout()
        components_grid.setContentsMargins(0, 0, 0, 0)
        components_grid.setHorizontalSpacing(8)
        components_grid.setVerticalSpacing(4)

        self.cover_checkbox = self._composer_check("Capa", bool(self.workspace.settings.get("pdf_include_cover", True)))
        self.cover_checkbox.toggled.connect(lambda value: self._update_pdf_setting("pdf_include_cover", bool(value)))
        self.index_checkbox = self._composer_check("Indice", bool(self.workspace.settings.get("pdf_include_index", True)))
        self.index_checkbox.toggled.connect(lambda value: self._update_pdf_setting("pdf_include_index", bool(value)))
        self.institutional_checkbox = self._composer_check("Pagina institucional", bool(self.workspace.settings.get("pdf_include_institutional", False)))
        self.institutional_checkbox.toggled.connect(lambda value: self._update_pdf_setting("pdf_include_institutional", bool(value)))
        self.composer_show_logo_checkbox = self._composer_check("Mostrar logo", bool(self.workspace.settings.get("pdf_show_client_logo", True)))
        self.composer_show_logo_checkbox.toggled.connect(lambda value: self._update_pdf_setting("pdf_show_client_logo", bool(value)))

        self.composer_show_oem_checkbox = self._composer_check(
            "Mostrar OEM",
            bool(self.workspace.settings.get("pdf_show_manufacturer_code", True)),
        )
        self.composer_show_oem_checkbox.toggled.connect(
            lambda value: self._update_pdf_setting("pdf_show_manufacturer_code", bool(value))
        )
        self.composer_policy_checks = {
            "show_vehicle_on_category": self._composer_check("Mostrar veiculo", profile.policy.resolve("show_vehicle_on_category")),
            "show_code": self._composer_check("Mostrar codigo", profile.policy.resolve("show_code")),
            "show_application": self._composer_check("Mostrar descricao", profile.policy.resolve("show_application")),
        }
        component_widgets = [
            self.cover_checkbox,
            self.index_checkbox,
            self.institutional_checkbox,
            self.composer_show_logo_checkbox,
            self.composer_show_oem_checkbox,
            *self.composer_policy_checks.values(),
        ]
        for index, check in enumerate(component_widgets):
            components_grid.addWidget(check, index // 2, index % 2)
            if check in self.composer_policy_checks.values():
                check.toggled.connect(self._on_composer_controls_changed)
        components_sec.addLayout(components_grid)

        layout_sec = self._add_composer_section("LAYOUT", True)
        self._remember_composer_section("layout", layout_sec)
        self.composer_layout_combo = self._composer_combo(
            [
                (LayoutStrategy.CURRENT_BEHAVIOR.value, "Atual"),
                (LayoutStrategy.CATEGORY_VEHICLE_PRODUCT_GRID.value, "Categoria + Veiculo + Grid"),
                (LayoutStrategy.PRODUCT_GRID.value, "Grid de produtos"),
                (LayoutStrategy.PRODUCT_LIST.value, "Lista de produtos"),
                (LayoutStrategy.CARDS.value, "Cards"),
            ],
            profile.layout_strategy.value,
        )
        self.composer_layout_combo.currentIndexChanged.connect(self._on_composer_controls_changed)
        layout_sec.addWidget(self._composer_control_card("Layout", self.composer_layout_combo))

        self.composer_group_combo = self._composer_combo(
            [
                ("Montadora → Veículo → Categoria", "Montadora -> Veiculo -> Categoria"),
                ("Montadora → Veículo → Ano → Categoria", "Montadora -> Veiculo -> Ano -> Categoria"),
            ],
            self.workspace.settings.get("catalog_group", "Montadora → Veículo → Categoria"),
        )
        self.composer_group_combo.currentIndexChanged.connect(self._set_composer_catalog_group)
        layout_sec.addWidget(self._composer_control_card("Fluxo", self.composer_group_combo))

        self.composer_columns_combo = self._composer_combo(
            [
                (1, "1 coluna"),
                (3, "3 colunas"),
                (4, "4 colunas"),
                (5, "5 colunas"),
                (8, "8 colunas mini"),
            ],
            int(self.workspace.settings.get("preview_columns", 4) or 4),
        )
        self.composer_columns_combo.currentIndexChanged.connect(self._set_composer_columns)
        layout_sec.addWidget(self._composer_control_card("Colunas", self.composer_columns_combo))

        self.composer_density_combo = self._composer_combo(
            [
                ("comfortable", "Confortavel"),
                ("compact", "Compacto"),
                ("mini", "Mini"),
            ],
            self.workspace.settings.get("catalog_card_density", "comfortable"),
        )
        self.composer_density_combo.currentIndexChanged.connect(self._set_composer_density)
        layout_sec.addWidget(self._composer_control_card("Densidade dos cards", self.composer_density_combo))

        self.composer_use_vehicle_checkbox = self.composer_policy_checks["show_vehicle_on_category"]
        self._apply_composer_column_support()

        advanced_sec = self._add_composer_section("AVANCADO", True)
        self.pdf_theme_combo = self._composer_combo(
            [(value, value) for value in DESIGN_REGISTRY.pdf_theme_names()],
            self.workspace.settings.get("pdf_theme", "AXION Premium"),
        )
        self.pdf_theme_combo.currentIndexChanged.connect(self._set_pdf_theme)
        advanced_sec.addWidget(self._composer_control_card("Tema PDF", self.pdf_theme_combo))

        self.theme_combo = self._composer_combo(
            [(name, name) for name in DESIGN_REGISTRY.client_theme_names()],
            self.workspace.settings.get("client_theme", "AXION Premium"),
        )
        self.theme_combo.currentIndexChanged.connect(self._set_client_theme)
        advanced_sec.addWidget(self._composer_control_card("Paleta", self.theme_combo))

        self.composer_category_image_combo = self._composer_combo(
            [
                (ImageStrategy.CURRENT_BEHAVIOR.value, "Categoria: atual"),
                (ImageStrategy.VEHICLE_ONLY.value, "Categoria: veiculo"),
                (ImageStrategy.NONE.value, "Categoria: sem imagem"),
            ],
            profile.category_image_strategy.value,
        )
        self.composer_category_image_combo.currentIndexChanged.connect(self._on_composer_controls_changed)
        advanced_sec.addWidget(self._composer_control_card("Imagem de categoria", self.composer_category_image_combo))

        self.composer_product_image_combo = self._composer_combo(
            [
                (ImageStrategy.CURRENT_BEHAVIOR.value, "Produto: atual"),
                (ImageStrategy.PRODUCT_ONLY.value, "Produto: produto"),
                (ImageStrategy.PRODUCT_WITH_VEHICLE.value, "Produto: produto + veiculo"),
                (ImageStrategy.NONE.value, "Produto: sem imagem"),
            ],
            profile.product_image_strategy.value,
        )
        self.composer_product_image_combo.currentIndexChanged.connect(self._on_composer_controls_changed)
        advanced_sec.addWidget(self._composer_control_card("Imagem de produto", self.composer_product_image_combo))

        self.composer_prompt_combo = self._composer_combo(
            [
                (PromptProfile.CURRENT_BEHAVIOR.value, "Prompt: atual"),
                (PromptProfile.AUTO_PARTS_CLEAN_CATALOG.value, "Prompt: autopecas"),
                (PromptProfile.AGRICULTURAL.value, "Prompt: agricola"),
                (PromptProfile.TRUCKS.value, "Prompt: caminhoes"),
                (PromptProfile.PREMIUM.value, "Prompt: premium"),
                (PromptProfile.CUSTOM.value, "Prompt: personalizado"),
            ],
            profile.prompt_profile.value,
        )
        self.composer_prompt_combo.currentIndexChanged.connect(self._on_composer_controls_changed)
        advanced_sec.addWidget(self._composer_control_card("Prompt externo", self.composer_prompt_combo))

        self.merge_checkbox = self._composer_check("Mesclar Direita/Esquerda", bool(self.workspace.settings.get("merge_left_right", True)))
        self.merge_checkbox.toggled.connect(self._set_merge_enabled)
        advanced_sec.addWidget(self.merge_checkbox)

        self._apply_composer_section_visibility()
        self.composer_layout.addStretch()
        self._composer_loading = False
        self._restore_composer_view_state(state)

    def _set_composer_profile(self) -> None:
        if getattr(self, "_composer_loading", False):
            return
        profile_id = str(self.composer_profile_combo.currentData() or "")
        self._catalog_composer.select_profile(profile_id)
        self._apply_catalog_composer_to_workspace()
        self._after_composer_setting_changed(f"Composição aplicada: {self._catalog_composer.active_profile.name}", refresh_panel=True)

    def _set_composer_catalog_sort(self) -> None:
        if getattr(self, "_composer_loading", False):
            return
        self.workspace.settings["catalog_sort"] = self.composer_sort_combo.currentData() or "Alfabética"
        self._after_composer_setting_changed("Organização atualizada")
        self._populate_tree(self.search_input.text() if hasattr(self, "search_input") else "")

    def _set_composer_catalog_group(self) -> None:
        if getattr(self, "_composer_loading", False):
            return
        self.workspace.settings["catalog_group"] = self.composer_group_combo.currentData() or "Montadora → Veículo → Categoria"
        self._after_composer_setting_changed("Estrutura do catálogo atualizada")
        self._populate_tree(self.search_input.text() if hasattr(self, "search_input") else "")

    def _on_composer_controls_changed(self) -> None:
        if getattr(self, "_composer_loading", False):
            return
        self._catalog_composer.update_appearance(str(self.composer_appearance_combo.currentData() or "axion_premium"))
        self._catalog_composer.update_layout(str(self.composer_layout_combo.currentData() or LayoutStrategy.CURRENT_BEHAVIOR.value))
        self._apply_composer_column_support()
        if hasattr(self, "composer_category_image_combo"):
            self._catalog_composer.update_category_image(str(self.composer_category_image_combo.currentData() or ImageStrategy.CURRENT_BEHAVIOR.value))
        if hasattr(self, "composer_product_image_combo"):
            self._catalog_composer.update_product_image(str(self.composer_product_image_combo.currentData() or ImageStrategy.CURRENT_BEHAVIOR.value))
        if hasattr(self, "composer_prompt_combo"):
            self._catalog_composer.update_prompt_profile(str(self.composer_prompt_combo.currentData() or PromptProfile.CURRENT_BEHAVIOR.value))
        policy_updates = {
            field: bool(check.isChecked())
            for field, check in getattr(self, "composer_policy_checks", {}).items()
        }
        if policy_updates:
            self._catalog_composer.update_policy(**policy_updates)
        self._apply_catalog_composer_to_workspace()
        self._after_composer_setting_changed("Composição atualizada")

    def _apply_catalog_composer_to_workspace(self) -> None:
        media_keys = (
            "vehicle_images",
            "vehicle_thumbs",
            "vehicle_prompts",
            "brand_logos",
            "brand_logo_prompts",
        )
        preserved = {
            key: dict(self.workspace.settings.get(key) or {})
            for key in media_keys
            if isinstance(self.workspace.settings.get(key), dict)
        }
        preserved_scalars = {
            key: self.workspace.settings.get(key)
            for key in (
                "preview_columns",
                "catalog_card_density",
                "pdf_show_client_logo",
                "pdf_show_manufacturer_code",
            )
            if key in self.workspace.settings
        }
        self._catalog_composer.apply_to_workspace(self.workspace)
        for key, previous in preserved.items():
            current = self.workspace.settings.get(key) if isinstance(self.workspace.settings.get(key), dict) else {}
            merged = dict(previous)
            merged.update({k: v for k, v in dict(current).items() if str(v or "").strip()})
            self.workspace.settings[key] = merged
        self.workspace.settings.update(preserved_scalars)

    def _after_composer_setting_changed(self, message: str, refresh_panel: bool = False) -> None:
        self._preview_service.invalidate()
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        if hasattr(self, "composer_status"):
            self.composer_status.setText(f"✓ {message}")
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText(f"✓ {message}")
        self._schedule_preview_refresh(delay=160)
        if refresh_panel:
            self._render_composer()

    def _apply_composer_and_update_preview(self) -> None:
        self._apply_catalog_composer_to_workspace()
        self._preview_service.invalidate()
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        if hasattr(self, "composer_status"):
            self.composer_status.setText("✓ Preview atualizado")
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText("✓ Preview atualizado pelo Compositor")
        self._render_canvas()

    def _render_inspector_legacy_form(self) -> None:
        self._clear_layout(self.inspector_layout)
        title = QLabel("Inspector"); title.setObjectName("panelTitle"); self.inspector_layout.addWidget(title)
        card = self._selected_card()
        self.inspector_status = QLabel("Auto Save ativo"); self.inspector_status.setObjectName("panelText"); self.inspector_layout.addWidget(self.inspector_status)

        preview_sec = self._add_collapsible_section("Preview", True)
        columns_label = QLabel("Colunas no preview"); columns_label.setObjectName("fieldLabel"); preview_sec.addWidget(columns_label)
        self.columns_combo = NoWheelComboBox(); self.columns_combo.setObjectName("inspectorCombo")
        for value in [3,4,5,8]: self.columns_combo.addItem(f"{value} colunas" + (" (mini)" if value == 8 else ""), value)
        idx = self.columns_combo.findData(int(self.workspace.settings.get("preview_columns", 3))); self.columns_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.columns_combo.currentIndexChanged.connect(self._set_preview_columns); preview_sec.addWidget(self.columns_combo)

        org_sec = self._add_collapsible_section("Organização do catálogo", True)
        sort_label = QLabel("Organização"); sort_label.setObjectName("fieldLabel"); org_sec.addWidget(sort_label)
        self.sort_combo = NoWheelComboBox(); self.sort_combo.setObjectName("inspectorCombo")
        for value in ["Alfabética", "Quantidade de produtos", "Quantidade de veículos"]: self.sort_combo.addItem(value, value)
        idx_sort = self.sort_combo.findData(self.workspace.settings.get("catalog_sort", "Alfabética")); self.sort_combo.setCurrentIndex(idx_sort if idx_sort >= 0 else 0)
        self.sort_combo.currentIndexChanged.connect(self._set_catalog_sort); org_sec.addWidget(self.sort_combo)
        group_label = QLabel("Estrutura"); group_label.setObjectName("fieldLabel"); org_sec.addWidget(group_label)
        self.group_combo = NoWheelComboBox(); self.group_combo.setObjectName("inspectorCombo")
        for value in ["Montadora → Veículo → Categoria", "Montadora → Veículo → Ano → Categoria"]: self.group_combo.addItem(value, value)
        idx_group = self.group_combo.findData(self.workspace.settings.get("catalog_group", "Montadora → Veículo → Categoria")); self.group_combo.setCurrentIndex(idx_group if idx_group >= 0 else 0)
        self.group_combo.currentIndexChanged.connect(self._set_catalog_group); org_sec.addWidget(self.group_combo)
        self.merge_checkbox = QCheckBox("Mesclar Direita/Esquerda")
        self.merge_checkbox.setObjectName("inspectorCheck"); self.merge_checkbox.setChecked(bool(self.workspace.settings.get("merge_left_right", True))); self.merge_checkbox.toggled.connect(self._set_merge_enabled); org_sec.addWidget(self.merge_checkbox)

        client_sec = self._add_collapsible_section("Cliente / Tema / PDF", True)
        pdf_theme_label = QLabel("Tema do PDF"); pdf_theme_label.setObjectName("fieldLabel"); client_sec.addWidget(pdf_theme_label)
        self.pdf_theme_combo = NoWheelComboBox(); self.pdf_theme_combo.setObjectName("inspectorCombo")
        for value in DESIGN_REGISTRY.pdf_theme_names():
            self.pdf_theme_combo.addItem(value, value)
        idx_pdf_theme = self.pdf_theme_combo.findData(self.workspace.settings.get("pdf_theme", "AXION Premium"))
        self.pdf_theme_combo.setCurrentIndex(idx_pdf_theme if idx_pdf_theme >= 0 else 0)
        self.pdf_theme_combo.currentIndexChanged.connect(self._set_pdf_theme); client_sec.addWidget(self.pdf_theme_combo)

        self.cover_checkbox = QCheckBox("Incluir capa automática")
        self.cover_checkbox.setObjectName("inspectorCheck")
        self.cover_checkbox.setChecked(bool(self.workspace.settings.get("pdf_include_cover", True)))
        self.cover_checkbox.toggled.connect(lambda v: self._update_pdf_setting("pdf_include_cover", bool(v)))
        client_sec.addWidget(self.cover_checkbox)
        self.index_checkbox = QCheckBox("Incluir índice automático")
        self.index_checkbox.setObjectName("inspectorCheck")
        self.index_checkbox.setChecked(bool(self.workspace.settings.get("pdf_include_index", True)))
        self.index_checkbox.toggled.connect(lambda v: self._update_pdf_setting("pdf_include_index", bool(v)))
        client_sec.addWidget(self.index_checkbox)
        self.institutional_checkbox = QCheckBox("Incluir página institucional")
        self.institutional_checkbox.setObjectName("inspectorCheck")
        self.institutional_checkbox.setChecked(bool(self.workspace.settings.get("pdf_include_institutional", False)))
        self.institutional_checkbox.toggled.connect(lambda v: self._update_pdf_setting("pdf_include_institutional", bool(v)))
        client_sec.addWidget(self.institutional_checkbox)

        cover_sec = self._add_collapsible_section("Informações da capa", True)
        for label, key in [
            ("Título do catálogo", "cover_title"),
            ("Subtítulo", "cover_subtitle"),
            ("Texto de apoio", "cover_support_text"),
            ("Ano", "cover_year"),
            ("Destaque 1", "cover_highlight_1"),
            ("Destaque 2", "cover_highlight_2"),
            ("Destaque 3", "cover_highlight_3"),
        ]:
            lab = QLabel(label); lab.setObjectName("fieldLabel"); cover_sec.addWidget(lab)
            field = QLineEdit(); field.setObjectName("inspectorField")
            field.setText(str(self.workspace.settings.get(key, ""))); field.setCursorPosition(0)
            field.textChanged.connect(lambda text, k=key: self._update_pdf_setting(k, text)); cover_sec.addWidget(field)
        cover_file = str(self.workspace.settings.get("cover_custom_path") or "")
        cover_info = self._panel_label(("Capa importada: " + Path(cover_file).name) if cover_file else "Capa automática ativa")
        cover_sec.addWidget(cover_info)
        import_cover = self._side_button("Importar capa")
        import_cover.clicked.connect(self._pick_cover_file)
        auto_cover = self._side_button("Capa automática")
        auto_cover.clicked.connect(self._clear_cover_file)
        self._add_button_column(cover_sec, [import_cover, auto_cover])

        inst_paths = list(self.workspace.settings.get("institutional_custom_paths") or [])
        legacy_inst = str(self.workspace.settings.get("institutional_custom_path") or "").strip()
        if legacy_inst and legacy_inst not in inst_paths:
            inst_paths.append(legacy_inst)
        if inst_paths:
            inst_label = f"{len(inst_paths)} arquivo(s) importado(s)"
        else:
            inst_label = "Automático ativo"
        inst_info = self._status_value_card("INSTITUCIONAL", inst_label)
        client_sec.addWidget(inst_info)
        import_inst = self._side_button("Importar institucionais")
        import_inst.clicked.connect(self._pick_institutional_file)
        auto_inst = self._side_button("Limpar institucional")
        auto_inst.clicked.connect(self._clear_institutional_file)
        self._add_button_column(client_sec, [import_inst, auto_inst])
        brand_page = QCheckBox("Gerar página automática de marcas")
        brand_page.setObjectName("inspectorCheck")
        brand_page.setChecked(bool(self.workspace.settings.get("institutional_auto_brand_page", False)))
        brand_page.toggled.connect(self._toggle_brand_page)
        client_sec.addWidget(brand_page)
        theme_label = QLabel("Paleta do cliente"); theme_label.setObjectName("fieldLabel"); client_sec.addWidget(theme_label)
        self.theme_combo = NoWheelComboBox(); self.theme_combo.setObjectName("inspectorCombo")
        for name in DESIGN_REGISTRY.client_theme_names(): self.theme_combo.addItem(name, name)
        idx_theme = self.theme_combo.findData(self.workspace.settings.get("client_theme", "AXION Premium"))
        self.theme_combo.setCurrentIndex(idx_theme if idx_theme >= 0 else 0)
        self.theme_combo.currentIndexChanged.connect(self._set_client_theme); client_sec.addWidget(self.theme_combo)
        preview = QLabel("Cores do PDF: principal e secundária")
        preview.setObjectName("themePreviewHint")
        client_sec.addWidget(preview)
        for label, key in [
            ("Nome da empresa", "catalog_company_name"),
            ("Nome do catalogo", "catalog_name"),
            ("Telefone", "catalog_phone"),
            ("WhatsApp", "catalog_whatsapp"),
            ("Site", "catalog_site"),
            ("Informacoes adicionais", "catalog_additional_info"),
        ]:
            lab = QLabel(label); lab.setObjectName("fieldLabel"); client_sec.addWidget(lab)
            field = QLineEdit(); field.setObjectName("inspectorField")
            field.setText(str(self.workspace.settings.get(key, ""))); field.setCursorPosition(0)
            field.textChanged.connect(lambda text, k=key: self._update_catalog_field(k, text)); client_sec.addWidget(field)
        logo_label = QLabel("Logo do cliente"); logo_label.setObjectName("fieldLabel"); client_sec.addWidget(logo_label)
        logo_path = str(self.workspace.settings.get("client_logo_path") or "")
        logo_info = self._panel_label(Path(logo_path).name if logo_path else "Nenhuma logo selecionada", tooltip=logo_path)
        client_sec.addWidget(logo_info)
        pick_logo = self._side_button("Buscar logo")
        pick_logo.clicked.connect(self._pick_client_logo)
        clear_logo = self._side_button("Limpar logo")
        clear_logo.clicked.connect(self._clear_client_logo)
        primary_color = self.workspace.settings.get("client_primary_color", "#0A84FF")
        secondary_color = self.workspace.settings.get("client_secondary_color", "#030303")
        primary_btn = self._side_button(f"Cor principal {primary_color}", tooltip="Alterar cor principal")
        primary_btn.clicked.connect(lambda: self._pick_client_color("client_primary_color"))
        secondary_btn = self._side_button(f"Cor secundária {secondary_color}", tooltip="Alterar cor secundária")
        secondary_btn.clicked.connect(lambda: self._pick_client_color("client_secondary_color"))
        self._add_button_column(client_sec, [pick_logo, clear_logo, primary_btn, secondary_btn])
        for label, key in [("Cabeçalho institucional", "client_header_text"), ("Rodapé institucional", "client_footer_text")]:
            field = QLineEdit(); field.setObjectName("inspectorField")
            field.setText(str(self.workspace.settings.get(key, ""))); field.setCursorPosition(0); field.setPlaceholderText(label)
            field.textChanged.connect(lambda text, k=key: self._update_pdf_setting(k, text)); client_sec.addWidget(field)
        institutional = QLineEdit(); institutional.setObjectName("inspectorField")
        institutional.setPlaceholderText("Texto institucional automático")
        institutional.setText(str(self.workspace.settings.get("institutional_text", ""))); institutional.setCursorPosition(0)
        institutional.textChanged.connect(lambda text: self._update_pdf_setting("institutional_text", text)); client_sec.addWidget(institutional)
        contact = QLineEdit(); contact.setObjectName("inspectorField")
        contact.setPlaceholderText("Contato institucional / site / telefone")
        contact.setText(str(self.workspace.settings.get("institutional_contact", ""))); contact.setCursorPosition(0)
        contact.textChanged.connect(lambda text: self._update_pdf_setting("institutional_contact", text)); client_sec.addWidget(contact)

        card_sec = self._add_collapsible_section("Edição dos cards", bool(card))
        if not card:
            text = QLabel("Selecione um card no canvas ou arraste para uma categoria da biblioteca."); text.setObjectName("panelText"); text.setWordWrap(True); card_sec.addWidget(text)
            self.inspector_layout.addStretch(); return
        if card.get("__merged"):
            merged_note = QLabel("Card mesclado Direita/Esquerda. Edição aplicada nos dois produtos de origem.")
            merged_note.setObjectName("panelText"); merged_note.setWordWrap(True); card_sec.addWidget(merged_note)
        for label, key in [("Código","code"),("Descrição","description"),("Código fabricante","manufacturer_code"),("Marca","brand"),("Montadora","automaker"),("Veículo","vehicle"),("Categoria","category"),("Imagem","image_path")]:
            self._field(card_sec, label, card.get(key, ""), key)
        btn_img = self._side_button("Importar pasta de imagens")
        btn_img.clicked.connect(self.import_images_requested.emit)
        up = self._side_button("Mover ↑")
        up.clicked.connect(lambda:self._move_selected(-1))
        down = self._side_button("Mover ↓")
        down.clicked.connect(lambda:self._move_selected(1))
        self._add_button_column(card_sec, [btn_img, up, down])
        help_text = QLabel("Arraste um card para outro para reordenar. Clique direito na biblioteca para excluir produto, categoria, veículo ou montadora.")
        help_text.setObjectName("panelText"); help_text.setWordWrap(True); card_sec.addWidget(help_text); self.inspector_layout.addStretch()

    def _render_inspector(self) -> None:
        self._clear_layout(self.inspector_layout)
        title = QLabel("Inspector")
        title.setObjectName("panelTitle")
        self.inspector_layout.addWidget(title)
        self.inspector_status = QLabel("Auto Save ativo")
        self.inspector_status.setObjectName("panelText")
        self.inspector_layout.addWidget(self.inspector_status)

        card = self._selected_card()
        item_sec = self._add_collapsible_section("Item selecionado", bool(card))
        if not card:
            empty = QLabel("Selecione um produto na biblioteca ou no preview.")
            empty.setObjectName("panelText")
            empty.setWordWrap(True)
            item_sec.addWidget(empty)
            self.inspector_layout.addStretch()
            return

        item_sec.addWidget(
            self._image_preview_box(
                str(card.get("image_path") or ""),
                "Preview simples do produto",
                height=136,
            )
        )
        if card.get("__merged"):
            merged_note = QLabel("Card mesclado Direita/Esquerda. Edicao aplicada nos produtos de origem.")
            merged_note.setObjectName("panelText")
            merged_note.setWordWrap(True)
            item_sec.addWidget(merged_note)

        for label, key in [
            ("Codigo", "code"),
            ("Descricao", "description"),
            ("OEM", "manufacturer_code"),
            ("Marca", "brand"),
            ("Montadora", "automaker"),
            ("Veiculo", "vehicle"),
            ("Categoria", "category"),
            ("Imagem", "image_path"),
        ]:
            self._field(item_sec, label, card.get(key, ""), key)

        action_sec = self._add_collapsible_section("Acoes do item", True)
        btn_img = self._side_button("Importar imagens")
        btn_img.clicked.connect(self.import_images_requested.emit)
        up = self._side_button("Mover para cima")
        up.clicked.connect(lambda: self._move_selected(-1))
        down = self._side_button("Mover para baixo")
        down.clicked.connect(lambda: self._move_selected(1))
        diag = self._side_button("Diagnostico")
        diag.clicked.connect(self.diagnostics_requested.emit)
        export = self._side_button("Gerar PDF", "primaryButton")
        export.clicked.connect(self.export_pdf_requested.emit)
        self._add_button_column(action_sec, [btn_img, up, down, diag, export])
        self.inspector_layout.addStretch()

    def _field(self, layout: QVBoxLayout, label: str, value: object, key: str) -> QLineEdit:
        title=QLabel(label); title.setObjectName("fieldLabel"); field=QLineEdit(); field.setObjectName("inspectorField"); field.setText(str(value or "")); field.setCursorPosition(0); field.textChanged.connect(lambda text,k=key:self._update_selected_field(k,text)); layout.addWidget(title); layout.addWidget(field); return field

    def _refresh_inspector_fields(self) -> None:
        self._render_inspector()
        if hasattr(self, "composer_layout"):
            self._render_composer()

    def _update_selected_field(self, key: str, value: str) -> None:
        card = self._selected_card()
        if not card: return
        targets = []
        if card.get("__merged") and card.get("__source_uids"):
            source_uids = set(card.get("__source_uids") or [])
            targets = [c for c in self._all_cards if str(c.get("__uid")) in source_uids]
        if not targets:
            targets = [card]
        for target in targets:
            if key in {"brand", "automaker", "vehicle", "category", "image_path"}:
                target[key] = self._normalize_automaker(value) if key == "automaker" else value
            elif len(targets) == 1:
                target[key] = value
            else:
                card[key] = value
        if key in {"brand", "automaker", "vehicle", "category"}:
            self._schedule_structure_refresh()
        elif key in {"description", "code", "manufacturer_code", "image_path"}:
            self._schedule_preview_refresh()
        if hasattr(self,"inspector_status"):
            self.inspector_status.setText("✓ Alteração em fila de Auto Save")
        self.workspace_changed.emit()
        self._save_workspace_snapshot()

    def _sync_catalog_simple_settings(self, overwrite_headers: bool = True) -> None:
        settings = self.workspace.settings
        company = str(settings.get("catalog_company_name") or settings.get("client_name") or self.workspace.project.client_name or "").strip()
        catalog_name = str(settings.get("catalog_name") or settings.get("cover_title") or self.workspace.project.name or "").strip()
        phone = str(settings.get("catalog_phone") or "").strip()
        whatsapp = str(settings.get("catalog_whatsapp") or "").strip()
        site = str(settings.get("catalog_site") or "").strip()
        additional = str(settings.get("catalog_additional_info") or "").strip()
        year_value = str(settings.get("cover_year") or "{year}").strip() or "{year}"

        if company:
            settings["client_name"] = company
            settings["pdf_header_brand"] = company
            self.workspace.project.client_name = company
        if catalog_name:
            settings["cover_title"] = catalog_name

        header_values = {
            "pdf_header_left": company,
            "pdf_header_center": catalog_name,
            "pdf_header_right": year_value,
        }
        contact_parts = [part for part in (whatsapp, phone) if part]
        footer_values = {
            "pdf_footer_left": site,
            "pdf_footer_center": " | ".join(contact_parts),
            "pdf_footer_right": "{page} / {total_pages}",
        }
        for key, value in {**header_values, **footer_values}.items():
            if overwrite_headers or not str(settings.get(key) or "").strip():
                settings[key] = value

        contact_lines = [part for part in (site, whatsapp, phone, additional) if part]
        if contact_lines:
            settings["institutional_contact"] = "\n".join(contact_lines)
            settings["client_footer_text"] = " | ".join(contact_lines[:3])


    def _generate_composer_footer_text(self, field: QTextEdit | None = None) -> None:
        company = str(
            self.workspace.settings.get("catalog_company_name")
            or self.workspace.project.client_name
            or self.workspace.project.name
            or ""
        ).strip()
        phone = str(self.workspace.settings.get("catalog_phone") or "").strip()
        whatsapp = str(self.workspace.settings.get("catalog_whatsapp") or "").strip()
        site = str(self.workspace.settings.get("catalog_site") or "").strip()
        extra = str(self.workspace.settings.get("catalog_additional_info") or "").strip()

        parts: list[str] = []
        if company:
            parts.append(company)
        contact_bits: list[str] = []
        if phone:
            contact_bits.append(f"Tel.: {phone}")
        if whatsapp:
            contact_bits.append(f"WhatsApp: {whatsapp}")
        if site:
            contact_bits.append(site)
        if contact_bits:
            parts.append(" | ".join(contact_bits))
        if extra:
            parts.append(extra)

        footer = " · ".join(parts).strip()
        if not footer:
            footer = "Informacoes comerciais, disponibilidade e aplicacoes sujeitas a confirmacao."

        if field is not None:
            previous = field.blockSignals(True)
            field.setPlainText(footer)
            field.blockSignals(previous)
        self._update_pdf_setting("client_footer_text", footer)
        self.workspace.settings["pdf_footer_left"] = footer
        self.workspace.settings["institutional_contact"] = footer
        if hasattr(self, "composer_status"):
            self.composer_status.setText("✓ Rodape automatico gerado")

    def _clear_composer_footer_text(self, field: QTextEdit | None = None) -> None:
        if field is not None:
            previous = field.blockSignals(True)
            field.setPlainText("")
            field.blockSignals(previous)
        self.workspace.settings["client_footer_text"] = ""
        self.workspace.settings["pdf_footer_left"] = ""
        self.workspace.settings["institutional_contact"] = ""
        self._preview_service.invalidate()
        if hasattr(self, "composer_status"):
            self.composer_status.setText("✓ Rodape limpo")
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._schedule_preview_refresh(delay=300)

    def _update_catalog_field(self, key: str, value: str) -> None:
        self.workspace.settings[key] = value
        self._sync_catalog_simple_settings(overwrite_headers=True)
        self._preview_service.invalidate()
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText("✓ Dados do catalogo salvos")
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._schedule_preview_refresh(delay=300)

    def _update_pdf_setting(self, key: str, value: str) -> None:
        self.workspace.settings[key] = value
        if key == "client_footer_text":
            self.workspace.settings["pdf_footer_left"] = value
            self.workspace.settings["institutional_contact"] = value
        if key == "client_name":
            self.workspace.project.client_name = value
            self.workspace.settings["pdf_header_brand"] = value
            if not self.workspace.settings.get("pdf_header_left"):
                self.workspace.settings["pdf_header_left"] = value
        self._preview_service.invalidate()
        if hasattr(self, "inspector_status"):
            self.inspector_status.setText("✓ Configuração do PDF salva")
        self.workspace_changed.emit()
        self._save_workspace_snapshot()
        self._schedule_preview_refresh(delay=900)

    def _set_preview_columns(self) -> None:
        value = self.columns_combo.currentData()
        if value:
            self.workspace.settings["preview_columns"] = int(value)
            self._preview_service.invalidate()
            if hasattr(self, "inspector_status"):
                self.inspector_status.setText(f"✓ PDF configurado para {int(value)} colunas")
            self.workspace_changed.emit()
            self._save_workspace_snapshot()
            self._schedule_preview_refresh(delay=40)

    def _set_catalog_sort(self) -> None:
        value = self.sort_combo.currentData() if hasattr(self, "sort_combo") else "Alfabética"
        self.workspace.settings["catalog_sort"] = value or "Alfabética"
        self._preview_service.invalidate()
        self.workspace_changed.emit(); self._save_workspace_snapshot(); self._populate_tree(self.search_input.text()); self._schedule_preview_refresh(delay=80)

    def _set_catalog_group(self) -> None:
        value = self.group_combo.currentData() if hasattr(self, "group_combo") else "Montadora → Veículo → Categoria"
        self.workspace.settings["catalog_group"] = value or "Montadora → Veículo → Categoria"
        self._preview_service.invalidate()
        self.workspace_changed.emit(); self._save_workspace_snapshot(); self._populate_tree(self.search_input.text()); self._schedule_preview_refresh(delay=80)

    def _set_merge_enabled(self, enabled: bool) -> None:
        self.workspace.settings["merge_left_right"]=bool(enabled); self._preview_service.invalidate(); self.workspace_changed.emit(); self._save_workspace_snapshot(); self._render_canvas()

    def _move_selected(self, delta:int) -> None:
        uid=self._selected_uid
        if not uid: return
        for page in self.workspace.pages:
            cards=page.get("cards",[])
            for idx,card in enumerate(cards):
                if str(card.get("__uid"))==uid:
                    new_idx=max(0,min(len(cards)-1,idx+delta))
                    if new_idx!=idx:
                        cards[idx],cards[new_idx]=cards[new_idx],cards[idx]; self._after_catalog_mutation("Ordem atualizada"); self._navigate_preview_to_library_item(uid=uid)
                    return

    def refresh_after_external_update(self, light: bool = False) -> None:
        self._all_cards = self._collect_cards()
        self._populate_tree(self.search_input.text() if hasattr(self, "search_input") else "")
        if light:
            self._schedule_preview_refresh(delay=250)
        else:
            self._render_canvas()
        self._refresh_inspector_fields()

    def _schedule_structure_refresh(self) -> None:
        self._structure_refresh_timer.start()

    def _schedule_preview_refresh(self, delay: int | None = None) -> None:
        if delay is not None:
            self._preview_render_timer.setInterval(delay)
        else:
            self._preview_render_timer.setInterval(500)
        self._preview_render_timer.start()

    def _apply_deferred_structure_refresh(self) -> None:
        self._all_cards = self._collect_cards()
        self._preview_service.invalidate()
        self._save_workspace_snapshot()
        self._populate_tree(self.search_input.text() if hasattr(self, "search_input") else "")
        self._schedule_preview_refresh(delay=80)

    def _clear_layout(self, layout) -> None:
        while layout.count():
            item=layout.takeAt(0)
            if item.widget(): item.widget().deleteLater()
            elif item.layout(): self._clear_layout(item.layout())
