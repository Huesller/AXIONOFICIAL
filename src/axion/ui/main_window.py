from pathlib import Path
import shutil
import re

from PySide6.QtCore import QObject, QThread, Qt, Signal, Slot, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHeaderView,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QProgressDialog,
    QCheckBox,
    QComboBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from axion.config.settings import SETTINGS
from axion.controllers.main_controller import MainController
from axion.core.workspace.workspace import Workspace
from axion.engines.asset_engine import ImageEngine
from axion.ui.dashboard.dashboard_view import DashboardView
from axion.ui.editor.editor_shell import EditorShell
from axion.ui.imports.import_preview_dialog import ImportPreviewDialog
from axion.ui.theme.axion_theme import AXION_QSS, light_axion_qss




MAX_RENDERED_ROWS = 200


class ImageImportWorker(QObject):
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, folder: Path, project_dir: Path, pages: list[dict]) -> None:
        super().__init__()
        self.folder = folder
        self.project_dir = project_dir
        self.pages = pages

    @Slot()
    def run(self) -> None:
        try:
            result = ImageEngine().import_and_link(self.folder, self.project_dir, self.pages)
        except Exception as exc:
            self.failed.emit(str(exc))
            return
        self.finished.emit(result)


class PdfExportWorker(QObject):
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, controller: MainController, workspace: Workspace, project_path: Path, output_path: Path | None = None) -> None:
        super().__init__()
        self.controller = controller
        self.workspace = workspace
        self.project_path = project_path
        self.output_path = output_path

    @Slot()
    def run(self) -> None:
        try:
            output_path = self.controller.export_catalog_pdf(self.workspace, self.project_path, self.output_path)
        except Exception as exc:
            self.failed.emit(str(exc))
            return
        self.finished.emit(output_path)


class SuggestionSummaryDialog(QDialog):
    apply_safe_requested = Signal()
    suggestions_requested = Signal()
    manual_reviews_requested = Signal()
    report_requested = Signal()

    def __init__(self, analysis, parent=None) -> None:
        super().__init__(parent)
        self.analysis = analysis
        self.setObjectName("axionDialog")
        self.setWindowTitle("AXION Intelligence")
        self.setMinimumWidth(560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(12)

        title = QLabel("Análise executiva")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        rows = [
            ("Produtos analisados", analysis.total_products),
            ("Sugestões automáticas", analysis.automatic_suggestions),
            ("Sugestões para revisão", analysis.review_suggestions),
            ("Sugestões manuais", analysis.manual_suggestions),
            ("Tempo estimado economizado", f"{analysis.estimated_minutes_saved} min"),
        ]
        rows = [
            ("Produtos analisados", analysis.total_products),
            ("Oportunidades encontradas", len(analysis.grouped_suggestions)),
            ("Revisoes acionaveis", analysis.manual_suggestions),
            ("Tempo estimado economizado", f"{analysis.estimated_minutes_saved} min"),
        ]
        if analysis.safe_corrections_available > 0:
            rows.insert(2, ("Correcoes seguras disponiveis", analysis.safe_corrections_available))
        for label, value in rows:
            item = QLabel(f"{label}: {value}")
            item.setObjectName("panelText")
            layout.addWidget(item)

        button_row = QHBoxLayout()
        safe_btn = QPushButton("Aplicar correcoes seguras")
        safe_btn.setObjectName("primaryButton")
        safe_btn.setEnabled(analysis.safe_corrections_available > 0)
        view_btn = QPushButton("Ver sugestões")
        view_btn.setObjectName("primaryButton")
        manual_btn = QPushButton("Ver revisoes acionaveis")
        manual_btn.setObjectName("secondaryButton")
        report_btn = QPushButton("Abrir relatório")
        report_btn.setObjectName("secondaryButton")
        close_btn = QPushButton("Fechar")
        close_btn.setObjectName("secondaryButton")
        safe_btn.clicked.connect(self.apply_safe_requested.emit)
        view_btn.clicked.connect(self.suggestions_requested.emit)
        manual_btn.clicked.connect(self.manual_reviews_requested.emit)
        report_btn.clicked.connect(self.report_requested.emit)
        close_btn.clicked.connect(self.accept)
        button_row.addWidget(safe_btn)
        button_row.addWidget(view_btn)
        button_row.addWidget(manual_btn)
        button_row.addWidget(report_btn)
        button_row.addStretch()
        button_row.addWidget(close_btn)
        layout.addLayout(button_row)


class ManualReviewDialog(QDialog):
    goto_requested = Signal(str)
    edit_requested = Signal(object)
    ignore_requested = Signal(str)

    def __init__(self, analysis, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("axionDialog")
        self.setWindowTitle("Revisoes acionaveis")
        self.setMinimumSize(860, 420)
        self._ignored_review_ids: set[str] = set()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)

        title = QLabel("Revisoes acionaveis")
        title.setObjectName("panelTitle")
        layout.addWidget(title)
        self.count_label = QLabel("")
        self.count_label.setObjectName("panelText")
        layout.addWidget(self.count_label)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Tipo", "Campo", "Atual", "Motivo", "Produto", "Codigo", "Acoes"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(44)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(6, 330)
        layout.addWidget(self.table, stretch=1)

        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        layout.addWidget(close)
        self.set_analysis(analysis)

    def set_analysis(self, analysis) -> None:
        self.table.setRowCount(0)
        visible_reviews = [review for review in analysis.manual_reviews if review.id not in self._ignored_review_ids]
        rendered_reviews = visible_reviews[:MAX_RENDERED_ROWS]
        if len(visible_reviews) > MAX_RENDERED_ROWS:
            self.count_label.setText(f"Exibindo {MAX_RENDERED_ROWS} de {len(visible_reviews)} revisoes acionaveis")
        else:
            self.count_label.setText(f"Revisoes acionaveis: {len(visible_reviews)}")
        for review in rendered_reviews:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setRowHeight(row, 44)
            values = [
                review.kind,
                self._field_label(review.field),
                review.current_value,
                review.reason,
                review.product_label,
                review.code,
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setData(Qt.ItemDataRole.UserRole, review.id)
                self.table.setItem(row, column, item)
            actions = QWidget()
            action_layout = QHBoxLayout(actions)
            action_layout.setContentsMargins(0, 0, 0, 0)
            action_layout.setSpacing(4)
            goto_btn = QPushButton("Ir para item")
            goto_btn.setObjectName("secondaryButton")
            goto_btn.setMinimumWidth(86)
            goto_btn.clicked.connect(lambda checked=False, uid=review.product_uid: self.goto_requested.emit(uid))
            edit_btn = QPushButton("Editar")
            edit_btn.setObjectName("primaryButton")
            edit_btn.setMinimumWidth(64)
            edit_btn.setEnabled(review.field in {"category", "vehicle", "automaker"})
            edit_btn.clicked.connect(lambda checked=False, item=review: self.edit_requested.emit(item))
            ignore_btn = QPushButton("Ignorar")
            ignore_btn.setObjectName("secondaryButton")
            ignore_btn.setMinimumWidth(72)
            ignore_btn.clicked.connect(lambda checked=False, rid=review.id: self._ignore_review(rid))
            ignore_btn.clicked.connect(lambda checked=False, rid=review.id: self.ignore_requested.emit(rid))
            action_layout.addWidget(goto_btn)
            action_layout.addWidget(edit_btn)
            action_layout.addWidget(ignore_btn)
            action_layout.addStretch()
            self.table.setCellWidget(row, 6, actions)
        if self.table.rowCount() == 0:
            self.table.setRowCount(1)
            self.table.setItem(0, 0, QTableWidgetItem("Nenhuma revisao acionavel encontrada."))

    def _ignore_review(self, review_id: str) -> None:
        self._ignored_review_ids.add(review_id)
        target_row = -1
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item and item.data(Qt.ItemDataRole.UserRole) == review_id:
                target_row = row
                break
        if target_row >= 0:
            self.table.removeRow(target_row)
        if self.table.rowCount() == 0:
            self.table.setRowCount(1)
            self.count_label.setText("Revisoes acionaveis: 0")
            self.table.setItem(0, 0, QTableWidgetItem("Nenhuma revisao acionavel encontrada."))

    @staticmethod
    def _field_label(field: str) -> str:
        return {
            "category": "Categoria",
            "vehicle": "Veiculo",
            "automaker": "Montadora",
        }.get(field, field)


class _LegacySuggestionListDialog(QDialog):
    apply_requested = Signal(str)

    def __init__(self, analysis, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("axionDialog")
        self.setWindowTitle("Sugestões")
        self.setMinimumSize(820, 460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)

        title = QLabel("Sugestões da AXION Intelligence")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Tipo", "Atual", "Sugestão", "Confiança", "Ação"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.table, stretch=1)

        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        layout.addWidget(close)
        self.set_analysis(analysis)

    def set_analysis(self, analysis) -> None:
        self.table.setRowCount(0)
        for suggestion in analysis.suggestions:
            row = self.table.rowCount()
            self.table.insertRow(row)
            values = [
                suggestion.kind,
                suggestion.current_value,
                suggestion.suggested_value,
                f"{suggestion.confidence}%",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setData(Qt.ItemDataRole.UserRole, suggestion.id)
                self.table.setItem(row, column, item)
            apply_btn = QPushButton("Aplicar")
            apply_btn.setObjectName("primaryButton")
            apply_btn.clicked.connect(lambda checked=False, sid=suggestion.id: self.apply_requested.emit(sid))
            self.table.setCellWidget(row, 4, apply_btn)
        if not analysis.suggestions:
            self.table.setRowCount(1)
            item = QTableWidgetItem("Nenhuma sugestão pendente.")
            self.table.setItem(0, 0, item)

class SuggestionListDialog(QDialog):
    apply_requested = Signal(str)
    apply_group_requested = Signal(str)
    apply_all_requested = Signal()
    undo_requested = Signal()
    refresh_requested = Signal()

    def __init__(self, analysis, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("axionDialog")
        self.setWindowTitle("Sugestoes")
        self.setMinimumSize(920, 560)
        self.analysis = analysis
        self.groups = list(analysis.grouped_suggestions)
        self.manual_reviews = list(analysis.manual_reviews)
        self._row_groups = []
        self._hidden_group_ids: set[str] = set()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)

        title = QLabel("Sugestoes agrupadas da AXION Intelligence")
        title.setObjectName("panelTitle")
        layout.addWidget(title)
        self.summary_label = QLabel("")
        self.summary_label.setObjectName("panelText")
        layout.addWidget(self.summary_label)

        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("Filtro"))
        self.filter_combo = QComboBox()
        self.filter_combo.setObjectName("inspectorCombo")
        self.filter_combo.addItems(["Todos", "Automaticas", "Revisao", "Manual", "Alias", "Categoria"])
        self.filter_combo.currentTextChanged.connect(self._populate_table)
        refresh_btn = QPushButton("Atualizar analise")
        refresh_btn.setObjectName("secondaryButton")
        refresh_btn.clicked.connect(self.refresh_requested.emit)
        self.apply_all_btn = QPushButton("Aplicar todos")
        self.apply_all_btn.setObjectName("primaryButton")
        self.apply_all_btn.setMinimumWidth(132)
        self.apply_all_btn.clicked.connect(self.apply_all_requested.emit)
        self.undo_btn = QPushButton("Desfazer ultima aplicação")
        self.undo_btn.setObjectName("secondaryButton")
        self.undo_btn.setMinimumWidth(176)
        self.undo_btn.setEnabled(False)
        self.undo_btn.clicked.connect(self.undo_requested.emit)
        filter_row.addWidget(self.filter_combo)
        filter_row.addStretch()
        filter_row.addWidget(self.apply_all_btn)
        filter_row.addWidget(self.undo_btn)
        filter_row.addWidget(refresh_btn)
        layout.addLayout(filter_row)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Tipo", "Veiculo/categoria", "Atual -> Sugestao", "Itens", "Confianca", "Acao"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(42)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(5, 110)
        self.table.itemSelectionChanged.connect(self._show_selected_group_details)
        layout.addWidget(self.table, stretch=1)

        details_title = QLabel("Produtos afetados")
        details_title.setObjectName("panelTitle")
        layout.addWidget(details_title)

        self.details_table = QTableWidget(0, 5)
        self.details_table.setHorizontalHeaderLabels(["Produto", "Codigo", "Campo", "Atual", "Sugestao"])
        self.details_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.details_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.details_table.verticalHeader().setVisible(False)
        self.details_table.verticalHeader().setDefaultSectionSize(28)
        self.details_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.details_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.details_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.details_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.details_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.details_table, stretch=1)

        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        layout.addWidget(close)
        self.set_analysis(analysis)

    def set_analysis(self, analysis) -> None:
        self.analysis = analysis
        self.groups = list(analysis.grouped_suggestions)
        self.manual_reviews = list(analysis.manual_reviews)
        self._populate_table()

    def refresh_analysis(self, analysis) -> None:
        self._hidden_group_ids.clear()
        self.set_analysis(analysis)

    def mark_group_applied(self, group_id: str, analysis=None) -> None:
        self._hidden_group_ids.add(group_id)
        if analysis is not None:
            self.set_analysis(analysis)
        else:
            self._populate_table()

    def group_by_id(self, group_id: str):
        return next((item for item in self.groups if item.id == group_id), None)

    def visible_groups(self):
        return list(self._filtered_groups())

    def mark_groups_applied(self, group_ids: set[str] | list[str] | tuple[str, ...], analysis=None) -> None:
        self._hidden_group_ids.update(str(group_id) for group_id in group_ids)
        if analysis is not None:
            self.set_analysis(analysis)
        else:
            self._populate_table()

    def set_undo_available(self, available: bool) -> None:
        if hasattr(self, "undo_btn"):
            self.undo_btn.setEnabled(available)

    def _populate_table(self) -> None:
        self.table.setRowCount(0)
        self.details_table.setRowCount(0)
        self._row_groups = []
        visible_groups = self._filtered_groups()
        visible_manual_reviews = self.manual_reviews if self._manual_rows_visible() else []
        total_visible = len(visible_groups) + len(visible_manual_reviews)
        group_slots = min(len(visible_groups), MAX_RENDERED_ROWS)
        manual_slots = max(0, MAX_RENDERED_ROWS - group_slots)
        rendered_groups = visible_groups[:group_slots]
        rendered_manual_reviews = visible_manual_reviews[:manual_slots]
        hidden_count = len(self._hidden_group_ids)
        rendered_text = (
            f" | Exibindo {MAX_RENDERED_ROWS} de {total_visible}"
            if total_visible > MAX_RENDERED_ROWS
            else ""
        )
        self.summary_label.setText(
            f"Oportunidades: {len(visible_groups)} | Produtos analisados: {self.analysis.total_products} | "
            f"Revisoes acionaveis: {len(self.manual_reviews)}"
            + rendered_text
            + (f" | Grupos aplicados nesta analise: {hidden_count}" if hidden_count else "")
        )
        if hasattr(self, "apply_all_btn"):
            self.apply_all_btn.setEnabled(bool(visible_groups))
        for group in rendered_groups:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setRowHeight(row, 42)
            self._row_groups.append(group)
            values = [
                group.kind,
                self._group_context(group),
                f"{group.current_value} -> {group.suggested_value}",
                group.affected_count,
                f"{group.confidence}%",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setData(Qt.ItemDataRole.UserRole, group.id)
                self.table.setItem(row, column, item)
            apply_btn = QPushButton("Aplicar")
            apply_btn.setObjectName("primaryButton")
            apply_btn.setMinimumWidth(86)
            apply_btn.clicked.connect(lambda checked=False, gid=group.id: self.apply_group_requested.emit(gid))
            self.table.setCellWidget(row, 5, apply_btn)
        if rendered_manual_reviews:
            for review in rendered_manual_reviews:
                row = self.table.rowCount()
                self.table.insertRow(row)
                self.table.setRowHeight(row, 42)
                self._row_groups.append(None)
                values = [
                    review.kind,
                    self._field_label(review.field),
                    f"{review.field}: {review.current_value}",
                    1,
                    "Manual",
                ]
                for column, value in enumerate(values):
                    item = QTableWidgetItem(str(value))
                    item.setData(Qt.ItemDataRole.UserRole, "")
                    self.table.setItem(row, column, item)
                action = QPushButton("Revisar")
                action.setObjectName("secondaryButton")
                action.setEnabled(False)
                self.table.setCellWidget(row, 5, action)
        if self._row_groups:
            self.table.selectRow(0)
            self._show_selected_group_details()
        else:
            self.table.setRowCount(1)
            item = QTableWidgetItem("Nenhuma sugestao pendente.")
            self.table.setItem(0, 0, item)

    def _filtered_groups(self):
        current_filter = self.filter_combo.currentText() if hasattr(self, "filter_combo") else "Todos"
        groups = [group for group in self.groups if group.id not in self._hidden_group_ids]
        if current_filter == "Todos":
            return groups
        if current_filter == "Automaticas":
            return [group for group in groups if not group.requires_review]
        if current_filter == "Revisao":
            return [group for group in groups if group.requires_review]
        if current_filter == "Manual":
            return []
        return [group for group in groups if group.kind == current_filter]

    def _manual_rows_visible(self) -> bool:
        current_filter = self.filter_combo.currentText() if hasattr(self, "filter_combo") else "Todos"
        return current_filter in {"Todos", "Manual"}

    def _selected_group(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self._row_groups):
            return None
        return self._row_groups[row]

    def _show_selected_group_details(self) -> None:
        group = self._selected_group()
        self.details_table.setRowCount(0)
        if group is None:
            return
        suggestions = group.suggestions[:MAX_RENDERED_ROWS]
        for suggestion in suggestions:
            row = self.details_table.rowCount()
            self.details_table.insertRow(row)
            self.details_table.setRowHeight(row, 28)
            values = [
                suggestion.product_index,
                suggestion.code,
                suggestion.field,
                suggestion.current_value,
                suggestion.suggested_value,
            ]
            for column, value in enumerate(values):
                self.details_table.setItem(row, column, QTableWidgetItem(str(value)))

    @staticmethod
    def _field_label(field: str) -> str:
        return {
            "category": "Categoria",
            "vehicle": "Veiculo",
            "automaker": "Montadora",
        }.get(field, field)

    def _group_context(self, group) -> str:
        if group.field == "category":
            return "Categoria"
        if group.field == "vehicle":
            return "Veiculo"
        return self._field_label(group.field)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()

        self.controller = MainController()
        self.current_workspace: Workspace | None = None
        self.current_project_path: Path | None = None
        self._pdf_thread: QThread | None = None
        self._pdf_worker: PdfExportWorker | None = None
        self._pdf_generating = False
        self._image_thread: QThread | None = None
        self._image_worker: ImageImportWorker | None = None
        self._image_importing = False
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(900)
        self._save_timer.timeout.connect(self._save_workspace_now)
        self.theme_mode = "Escuro AXION"
        self._last_suggestion_undo: list[dict] = []

        self.setWindowTitle(SETTINGS.app_name)
        self.setMinimumSize(1024, 720)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self.show_dashboard()

    def show_dashboard(self) -> None:
        dashboard = DashboardView()
        dashboard.create_project_requested.connect(self.create_project)
        dashboard.import_client_package_requested.connect(self.import_client_package)
        dashboard.generate_catalog_requested.connect(self.generate_catalog)
        dashboard.open_project_requested.connect(self.open_project)
        dashboard.open_picker_requested.connect(self.open_project_picker)
        dashboard.delete_project_requested.connect(self.delete_project)
        dashboard.settings_requested.connect(self.open_settings_dialog)
        dashboard.refresh_recent_projects(self.controller.recent_projects())
        self.setCentralWidget(dashboard)


    def delete_project(self, path: str) -> None:
        if not path:
            return
        answer = QMessageBox.question(
            self,
            "Excluir projeto",
            "Excluir este projeto da AXION?\n\nA pasta do projeto será removida quando existir.\nO item também sairá da lista de recentes.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.controller.delete_project(path)
        except Exception as exc:
            QMessageBox.critical(self, "Erro", f"Não foi possível excluir o projeto.\n\n{exc}")
            return
        self.show_dashboard()

    def _apply_theme_mode(self, value: str) -> None:
        self.theme_mode = value or "Escuro AXION"
        app = QApplication.instance()
        if not app:
            return
        app.setStyleSheet(light_axion_qss() if self.theme_mode.startswith("Claro") else AXION_QSS)

    def open_settings_dialog(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("Configurações AXION")
        dialog.setMinimumWidth(520)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(12)

        title = QLabel("AXION")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        about = QLabel("Marca: AXION\nEmpresa: AXION SISTEMAS LTDA\nOrganize.\nTransforme.\nPublique.")
        about.setObjectName("panelText")
        about.setWordWrap(True)
        layout.addWidget(about)

        layout.addWidget(QLabel("Tema do sistema"))
        theme_combo = QComboBox()
        theme_combo.setObjectName("inspectorCombo")
        theme_combo.addItems(["Escuro AXION", "Claro técnico"])
        theme_combo.setCurrentText(self.theme_mode)
        theme_combo.currentTextChanged.connect(self._apply_theme_mode)
        layout.addWidget(theme_combo)

        autosave = QCheckBox("Auto Save ativo")
        autosave.setObjectName("inspectorCheck")
        autosave.setChecked(True)
        layout.addWidget(autosave)

        layout.addWidget(QLabel("Preferências visuais e configurações do projeto ficam salvas automaticamente."))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(dialog.accept)
        layout.addWidget(buttons)
        dialog.exec()

    def create_project(self, name: str, client_name: str) -> None:
        try:
            workspace, path = self.controller.create_empty_project(name=name, client_name=client_name)
        except Exception as exc:
            QMessageBox.critical(self, "Erro", f"Não foi possível criar o projeto.\n\n{exc}")
            return
        self.show_editor(workspace, path)

    def import_client_package(self) -> None:
        package_path, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar pacote do cliente",
            "",
            "Dados AXION (*.zip *.xlsx *.xlsm *.db *.sqlite *.sqlite3 *.json)",
        )
        if not package_path:
            return

        default_name = "Projeto 001 - Catalogo Comercial" if "BASE" in Path(package_path).name.upper() else Path(package_path).stem
        project_name, ok = QInputDialog.getText(self, "Nome do Projeto", "Nome do projeto:", text=default_name)
        if not ok or not project_name.strip():
            return

        try:
            preview = self.controller.preview_import_source(Path(package_path))
        except Exception as exc:
            QMessageBox.critical(self, "Erro", f"Não foi possível analisar o arquivo.\n\n{exc}")
            return

        dialog = ImportPreviewDialog(preview, self)
        if dialog.exec() != ImportPreviewDialog.DialogCode.Accepted:
            return

        try:
            workspace, path, result = self.controller.create_catalog_from_client_package(Path(package_path), project_name.strip())
        except Exception as exc:
            QMessageBox.critical(self, "Erro", f"Não foi possível importar o pacote do cliente.\n\n{exc}")
            return

        stats = result.get("stats", {}) if isinstance(result, dict) else {}
        products = result.get("products", []) if isinstance(result, dict) else []
        QMessageBox.information(
            self,
            "Projeto importado",
            (
                f"Projeto: {project_name.strip()}\n"
                f"Produtos lidos: {len(products)}\n"
                f"Novos: {stats.get('inserted', 0)}\n"
                f"Atualizados: {stats.get('updated', 0)}\n"
                f"Ignorados: {stats.get('ignored', 0)}\n"
                f"Páginas automáticas: {len(workspace.pages)}\n\n"
                "Abrindo editor..."
            ),
        )
        self.show_editor(workspace, path)

    def generate_catalog(self) -> None:
        excel_path, _ = QFileDialog.getOpenFileName(self, "Selecionar Base Mestre Excel", "", "Planilhas Excel (*.xlsx)")
        if not excel_path:
            return
        default_name = Path(excel_path).stem
        project_name, ok = QInputDialog.getText(self, "Nome do Projeto", "Nome do catálogo:", text=default_name)
        if not ok or not project_name.strip():
            return
        try:
            workspace, path, total_products = self.controller.create_catalog_from_excel(
                Path(excel_path),
                project_name.strip(),
                client_name="AXION",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Erro", f"Não foi possível gerar o catálogo.\n\n{exc}")
            return
        QMessageBox.information(self, "Catálogo Gerado", f"Produtos importados: {total_products}\nPáginas geradas: {len(workspace.pages)}")
        self.show_editor(workspace, path)

    def import_or_update_current_project(self) -> None:
        if not self.current_workspace or not self.current_project_path:
            QMessageBox.warning(self, "Importação", "Abra um projeto antes de atualizar a biblioteca.")
            return

        source_path, _ = QFileDialog.getOpenFileName(
            self,
            "Importar ou atualizar biblioteca",
            "",
            "Dados AXION (*.zip *.xlsx *.xlsm *.db *.sqlite *.sqlite3 *.json)",
        )
        if not source_path:
            return

        try:
            preview = self.controller.preview_import_source(
                Path(source_path),
                Path(self.current_workspace.project.database_path),
            )
        except Exception as exc:
            QMessageBox.critical(self, "Erro", f"Não foi possível analisar o arquivo.\n\n{exc}")
            return

        dialog = ImportPreviewDialog(preview, self)
        if dialog.exec() != ImportPreviewDialog.DialogCode.Accepted:
            return

        try:
            workspace, result = self.controller.update_catalog_from_source(
                self.current_workspace,
                self.current_project_path,
                Path(source_path),
            )
        except Exception as exc:
            QMessageBox.critical(self, "Erro", f"Não foi possível atualizar a biblioteca.\n\n{exc}")
            return

        stats = result.get("stats", {})
        QMessageBox.information(
            self,
            "Biblioteca atualizada",
            (
                f"Novos: {stats.get('inserted', 0)}\n"
                f"Atualizados: {stats.get('updated', 0)}\n"
                f"Ignorados: {stats.get('ignored', 0)}\n"
                f"Páginas: {len(workspace.pages)}"
            ),
        )
        self.show_editor(workspace, self.current_project_path)

    def import_images_for_current_project(self) -> None:
        if not self.current_workspace or not self.current_project_path:
            QMessageBox.warning(self, "Imagens", "Abra um projeto antes de importar imagens.")
            return
        if self._image_importing:
            QMessageBox.information(self, "Imagens", "A importação de imagens já está em andamento.")
            return
        folder = QFileDialog.getExistingDirectory(self, "Selecionar pasta base das imagens")
        if not folder:
            return

        self._image_importing = True
        self.statusBar().showMessage("Indexando imagens em segundo plano... sem duplicar arquivos pesados.")

        self._image_thread = QThread(self)
        self._image_worker = ImageImportWorker(Path(folder), self.current_project_path.parent, self.current_workspace.pages)
        self._image_worker.moveToThread(self._image_thread)
        self._image_thread.started.connect(self._image_worker.run)
        self._image_worker.finished.connect(self._on_image_import_finished)
        self._image_worker.failed.connect(self._on_image_import_failed)
        self._image_worker.finished.connect(self._image_thread.quit)
        self._image_worker.failed.connect(self._image_thread.quit)
        self._image_thread.finished.connect(self._image_thread.deleteLater)
        self._image_thread.finished.connect(self._clear_image_worker)
        self._image_thread.start()

    @Slot(object)
    def _on_image_import_finished(self, result: object) -> None:
        self._image_importing = False
        if self.current_workspace:
            self.current_workspace.settings["image_engine"] = {
                "scanned": getattr(result, "scanned", 0),
                "copied": getattr(result, "copied", 0),
                "matched": getattr(result, "matched", 0),
                "thumbnails": getattr(result, "thumbnails", 0),
                "target_dir": str(getattr(result, "target_dir", "") or ""),
            }
        self._save_workspace_now()
        editor = self.centralWidget()
        if hasattr(editor, "refresh_after_external_update"):
            editor.refresh_after_external_update(light=True)
        self.statusBar().showMessage("Image Engine concluído.", 7000)
        QMessageBox.information(
            self,
            "Image Engine concluído",
            (
                f"Imagens encontradas: {getattr(result, 'scanned', 0)}\n"
                f"Imagens copiadas fisicamente: {getattr(result, 'copied', 0)}\n"
                f"Thumbnails leves geradas/atualizadas: {getattr(result, 'thumbnails', 0)}\n"
                f"Produtos vinculados por codigo interno/fabricante: {getattr(result, 'matched', 0)}"
            ),
        )

    @Slot(str)
    def _on_image_import_failed(self, error: str) -> None:
        self._image_importing = False
        self.statusBar().showMessage("Falha ao importar imagens.", 7000)
        QMessageBox.critical(self, "Imagens", f"Não foi possível importar as imagens.\n\n{error}")

    @Slot()
    def _clear_image_worker(self) -> None:
        self._image_worker = None
        self._image_thread = None

    @staticmethod
    def _image_tokens(path: Path) -> set[str]:
        return ImageEngine.tokens_for_path(path)

    @staticmethod
    def _find_image_for_card(card: dict, index: dict[str, Path]) -> Path | None:
        return ImageEngine.find_image_for_card(card, index)

    def open_project_picker(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Abrir Projeto AXION", str(SETTINGS.projects_dir), "Projeto AXION (*.axion)")
        if path:
            self.open_project(path)

    def open_project(self, path: str) -> None:
        try:
            workspace, project_path = self.controller.open_project(path)
        except Exception as exc:
            QMessageBox.critical(self, "Erro", f"Não foi possível abrir o projeto.\n\n{exc}")
            return
        self.show_editor(workspace, project_path)

    def show_editor(self, workspace: Workspace, path: Path) -> None:
        self.current_workspace = workspace
        self.current_project_path = path
        editor = EditorShell(workspace=workspace, project_path=path)
        editor.back_to_dashboard_requested.connect(self.show_dashboard)
        editor.workspace_changed.connect(self.save_workspace)
        editor.export_pdf_requested.connect(self.export_catalog_pdf)
        editor.import_requested.connect(self.import_or_update_current_project)
        editor.import_images_requested.connect(self.import_images_for_current_project)
        editor.diagnostics_requested.connect(self.export_catalog_diagnostics)
        editor.observation_requested.connect(self.export_observation_report)
        self.setCentralWidget(editor)


    def export_observation_report(self) -> None:
        if not self.current_workspace or not self.current_project_path:
            QMessageBox.warning(self, "Observation Engine", "Abra um projeto antes de analisar a organizacao.")
            return
        try:
            analysis = self.controller.analyze_suggestions(self.current_workspace)
            report_path = self.controller.export_suggestion_report(self.current_workspace, self.current_project_path, analysis=analysis)
        except Exception as exc:
            QMessageBox.critical(self, "Erro", f"Nao foi possivel analisar a organizacao.\n\n{exc}")
            return
        dialog = SuggestionSummaryDialog(analysis, self)
        dialog.apply_safe_requested.connect(lambda: self._apply_safe_suggestions_from_dialog(dialog))
        dialog.suggestions_requested.connect(lambda: self._open_suggestion_list(dialog))
        dialog.manual_reviews_requested.connect(lambda: self._open_manual_reviews(dialog))
        dialog.report_requested.connect(lambda: self._open_report_path(report_path))
        dialog.exec()

    def _open_report_path(self, path: Path) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _open_suggestion_list(self, summary_dialog: QDialog | None = None) -> None:
        if not self.current_workspace:
            return
        analysis = getattr(summary_dialog, "analysis", None) if summary_dialog else None
        if summary_dialog:
            summary_dialog.accept()
        analysis = analysis or self.controller.analyze_suggestions(self.current_workspace)
        dialog = SuggestionListDialog(analysis, self)
        dialog.apply_requested.connect(lambda suggestion_id: self._apply_suggestion_from_dialog(suggestion_id, dialog))
        dialog.apply_group_requested.connect(lambda group_id: self._apply_suggestion_group_from_dialog(group_id, dialog))
        dialog.apply_all_requested.connect(lambda: self._apply_all_suggestion_groups_from_dialog(dialog))
        dialog.undo_requested.connect(lambda: self._undo_last_suggestion_batch(dialog))
        dialog.set_undo_available(bool(self._last_suggestion_undo))
        dialog.refresh_requested.connect(lambda: self._refresh_suggestion_dialog(dialog))
        dialog.exec()

    def _open_manual_reviews(self, summary_dialog: QDialog | None = None) -> None:
        if not self.current_workspace:
            return
        analysis = getattr(summary_dialog, "analysis", None) if summary_dialog else None
        if summary_dialog:
            summary_dialog.accept()
        analysis = analysis or self.controller.analyze_suggestions(self.current_workspace)
        dialog = ManualReviewDialog(analysis, self)
        dialog.goto_requested.connect(self._go_to_review_item)
        dialog.edit_requested.connect(lambda review: self._edit_manual_review(review, dialog))
        dialog.exec()

    def _refresh_suggestion_dialog(self, dialog: SuggestionListDialog) -> None:
        if not self.current_workspace:
            return
        dialog.refresh_analysis(self.controller.analyze_suggestions(self.current_workspace))
        self.statusBar().showMessage("Analise atualizada.", 4000)

    def _refresh_after_suggestion_mutation(self, message: str) -> None:
        editor = self.centralWidget()
        if hasattr(editor, "_after_catalog_mutation"):
            editor._after_catalog_mutation(message)
        else:
            self.save_workspace()

    def _snapshot_suggestions_for_undo(self, suggestions) -> list[dict]:
        if not self.current_workspace:
            return []
        snapshot: list[dict] = []
        seen: set[tuple[str, int, str]] = set()
        for suggestion in suggestions:
            card = self._find_workspace_card(suggestion.product_uid, suggestion.product_index)
            if card is None:
                continue
            current_value = str(card.get(suggestion.field) or "").strip()
            if current_value != suggestion.current_value:
                continue
            key = (str(suggestion.product_uid), int(suggestion.product_index or 0), str(suggestion.field))
            if key in seen:
                continue
            seen.add(key)
            snapshot.append(
                {
                    "product_uid": suggestion.product_uid,
                    "product_index": suggestion.product_index,
                    "field": suggestion.field,
                    "old_value": card.get(suggestion.field),
                    "new_value": suggestion.apply_value,
                    "code": suggestion.code,
                }
            )
        return snapshot

    def _undo_last_suggestion_batch(self, dialog: SuggestionListDialog | None = None) -> None:
        if not self.current_workspace or not self._last_suggestion_undo:
            QMessageBox.information(self, "Desfazer", "Nenhuma aplicação recente para desfazer.")
            if dialog is not None:
                dialog.set_undo_available(False)
            return
        restored = 0
        for item in reversed(self._last_suggestion_undo):
            card = self._find_workspace_card(str(item.get("product_uid") or ""), int(item.get("product_index") or 0))
            if card is None:
                continue
            field = str(item.get("field") or "")
            if not field:
                continue
            card[field] = item.get("old_value")
            restored += 1
        self._last_suggestion_undo = []
        self._refresh_after_suggestion_mutation(f"{restored} alteração(ões) desfeita(s)")
        if dialog is not None:
            dialog.set_undo_available(False)
            dialog.refresh_analysis(self.controller.analyze_suggestions(self.current_workspace))
        self.statusBar().showMessage(f"{restored} alteração(ões) desfeita(s) e salvas.", 6000)

    def _apply_all_suggestion_groups_from_dialog(self, dialog: SuggestionListDialog) -> None:
        if not self.current_workspace:
            return
        groups = dialog.visible_groups()
        if not groups:
            QMessageBox.information(self, "Aplicar todos", "Nenhuma sugestão disponível no filtro atual.")
            return
        total_items = sum(group.affected_count for group in groups)
        current_filter = dialog.filter_combo.currentText() if hasattr(dialog, "filter_combo") else "Todos"
        answer = QMessageBox.question(
            self,
            "Aplicar todos",
            (
                f"Aplicar {len(groups)} grupo(s), totalizando {total_items} item(ns)?\n\n"
                f"Filtro atual: {current_filter}\n\n"
                "Codigos, imagens e metadados serao preservados. "
                "Voce podera desfazer esta aplicacao enquanto a janela permanecer aberta."
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        suggestions = []
        for group in groups:
            suggestions.extend(group.suggestions)
        self._last_suggestion_undo = self._snapshot_suggestions_for_undo(suggestions)

        progress = QProgressDialog("Aplicando sugestões...", "Cancelar", 0, len(groups), self)
        progress.setWindowTitle("Aplicar todos")
        progress.setWindowModality(Qt.WindowModality.ApplicationModal)
        progress.setMinimumDuration(0)

        applied_total = 0
        applied_group_ids: list[str] = []
        skipped_groups = 0
        applied_by_field: dict[str, int] = {}
        for index, group in enumerate(groups, start=1):
            progress.setValue(index - 1)
            progress.setLabelText(
                f"Aplicando {index}/{len(groups)}: {group.kind} "
                f"{group.current_value} -> {group.suggested_value}"
            )
            QApplication.processEvents()
            if progress.wasCanceled():
                break
            applied = self.controller.apply_known_suggestions(self.current_workspace, group.suggestions)
            if applied:
                applied_total += len(applied)
                applied_group_ids.append(group.id)
                applied_by_field[group.field] = applied_by_field.get(group.field, 0) + len(applied)
            else:
                skipped_groups += 1

        progress.setValue(len(groups))
        self._refresh_after_suggestion_mutation(f"{applied_total} sugestão(ões) aplicada(s)")
        dialog.mark_groups_applied(applied_group_ids, self.controller.analyze_suggestions(self.current_workspace))
        dialog.set_undo_available(bool(self._last_suggestion_undo))

        field_labels = {
            "category": "Categorias",
            "vehicle": "Veiculos",
            "automaker": "Montadoras",
        }
        summary_lines = [
            f"Grupos aplicados: {len(applied_group_ids)}",
            f"Itens atualizados: {applied_total}",
            f"Grupos ignorados: {skipped_groups}",
        ]
        for field, total in sorted(applied_by_field.items()):
            summary_lines.append(f"{field_labels.get(field, field)}: {total}")
        if progress.wasCanceled():
            summary_lines.append("Operação cancelada antes de concluir todos os grupos.")
        QMessageBox.information(
            self,
            "Aplicar todos concluído",
            "\n".join(summary_lines),
        )
        self.statusBar().showMessage(f"{applied_total} sugestão(ões) aplicada(s) e salvas.", 7000)


    def _apply_suggestion_from_dialog(self, suggestion_id: str, dialog: SuggestionListDialog) -> None:
        if not self.current_workspace:
            return
        suggestion = self.controller.apply_suggestion(self.current_workspace, suggestion_id)
        if suggestion is None:
            QMessageBox.warning(
                self,
                "Sugestao",
                "Esta sugestao nao pode mais ser aplicada porque o produto mudou. Execute a analise novamente.",
            )
            dialog.set_analysis(self.controller.analyze_suggestions(self.current_workspace))
            return
        self._refresh_after_suggestion_mutation("Sugestao aplicada")
        dialog.set_analysis(self.controller.analyze_suggestions(self.current_workspace))
        self.statusBar().showMessage("Sugestao aplicada e salva no projeto.", 5000)

    def _apply_suggestion_group_from_dialog(self, group_id: str, dialog: SuggestionListDialog) -> None:
        if not self.current_workspace:
            return
        group = dialog.group_by_id(group_id)
        if group is None:
            dialog.mark_group_applied(group_id)
            self.statusBar().showMessage("Grupo aplicado com sucesso", 5000)
            return
        answer = QMessageBox.question(
            self,
            "Aplicar itens",
            (
                f"Aplicar este grupo em {group.affected_count} item(ns)?\n\n"
                f"{group.kind}: {group.current_value} -> {group.suggested_value}\n\n"
                "Codigos, imagens e metadados serao preservados."
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        applied = self.controller.apply_known_suggestions(self.current_workspace, group.suggestions)
        if not applied:
            dialog.mark_group_applied(group_id)
            self.statusBar().showMessage("Grupo aplicado com sucesso", 5000)
            return
        self._refresh_after_suggestion_mutation("Grupo aplicado com sucesso")
        dialog.mark_group_applied(group_id)
        self.statusBar().showMessage("Grupo aplicado com sucesso", 5000)

    def _go_to_review_item(self, product_uid: str) -> None:
        editor = self.centralWidget()
        if hasattr(editor, "select_product_by_uid") and editor.select_product_by_uid(product_uid):
            self.statusBar().showMessage("Item selecionado na biblioteca e aberto no inspector.", 4000)
            return
        QMessageBox.warning(self, "Revisao manual", "Nao foi possivel localizar este item na biblioteca.")

    def _edit_manual_review(self, review, dialog: ManualReviewDialog) -> None:
        if not self.current_workspace:
            return
        field = review.field
        if field not in {"category", "vehicle", "automaker"}:
            QMessageBox.information(self, "Revisao manual", "Este campo deve ser revisado diretamente no inspector.")
            return
        card = self._find_workspace_card(review.product_uid, review.product_index)
        if card is None:
            QMessageBox.warning(self, "Revisao manual", "Produto nao encontrado. Atualize a analise.")
            return
        labels = {"category": "categoria", "vehicle": "veiculo", "automaker": "montadora"}
        current = str(card.get(field) or "").strip()
        value, ok = QInputDialog.getText(
            self,
            "Editar revisao manual",
            f"Novo valor para {labels[field]}:",
            text=current,
        )
        if not ok:
            return
        card[field] = value.strip()
        self._refresh_after_suggestion_mutation("Revisao manual atualizada")
        self._go_to_review_item(str(card.get("__uid") or review.product_uid))
        dialog.set_analysis(self.controller.analyze_suggestions(self.current_workspace))
        self.statusBar().showMessage("Revisao manual atualizada e salva.", 5000)

    def _find_workspace_card(self, product_uid: str, product_index: int = 0) -> dict | None:
        if not self.current_workspace:
            return None
        cards: list[dict] = []
        for page in self.current_workspace.pages:
            cards.extend(page.get("cards", []))
        for card in cards:
            if str(card.get("__uid") or "") == str(product_uid or ""):
                return card
        if str(product_uid or "").startswith("index:") and 1 <= product_index <= len(cards):
            return cards[product_index - 1]
        return None

    def _apply_safe_suggestions_from_dialog(self, dialog: SuggestionSummaryDialog) -> None:
        if not self.current_workspace:
            return
        analysis = self.controller.analyze_suggestions(self.current_workspace)
        count = analysis.safe_corrections_available
        if count <= 0:
            QMessageBox.information(self, "Sugestao", "Nenhuma correcao segura disponivel.")
            return
        answer = QMessageBox.question(
            self,
            "Aplicar correcoes seguras",
            (
                f"Aplicar {count} correcao(oes) segura(s)?\n\n"
                "Somente aliases com confianca 100% serao aplicados.\n"
                "Categorias e veiculos nao serao aplicados automaticamente."
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        applied = self.controller.apply_safe_suggestions(self.current_workspace)
        self._refresh_after_suggestion_mutation(f"{len(applied)} correcao(oes) segura(s) aplicadas")
        dialog.accept()
        self.statusBar().showMessage(f"{len(applied)} correcao(oes) segura(s) aplicadas e salvas.", 5000)


    def export_catalog_diagnostics(self) -> None:
        if not self.current_workspace or not self.current_project_path:
            QMessageBox.warning(self, "Diagnóstico", "Abra um projeto antes de gerar o diagnóstico.")
            return
        try:
            path = self.controller.export_catalog_diagnostics(self.current_workspace, self.current_project_path)
            summary = self.controller.catalog_diagnostics_summary(self.current_workspace)
        except Exception as exc:
            QMessageBox.critical(self, "Erro", f"Não foi possível gerar o diagnóstico.\n\n{exc}")
            return
        QMessageBox.information(
            self,
            "Diagnóstico gerado",
            f"{summary}\n\nRelatório salvo em:\n{path}",
        )

    def save_workspace(self) -> None:
        if self.current_workspace and self.current_project_path:
            self._save_timer.start()

    def _save_workspace_now(self) -> None:
        if self.current_workspace and self.current_project_path:
            try:
                self.controller.save_workspace(self.current_workspace, self.current_project_path)
            except Exception as exc:
                self.statusBar().showMessage(f"Falha no Auto Save: {exc}", 8000)

    def export_catalog_pdf(self) -> None:
        if not self.current_workspace or not self.current_project_path:
            QMessageBox.warning(self, "PDF", "Nenhum projeto aberto para exportar.")
            return
        if self._pdf_generating:
            QMessageBox.information(self, "PDF", "A geração do PDF já está em andamento. Aguarde finalizar.")
            return

        safe_name = "".join(ch if ch.isalnum() or ch in "-_ " else "_" for ch in self.current_workspace.project.name).strip() or "catalogo"
        suggested = str(Path.home() / "Downloads" / f"{safe_name}.pdf")
        output_file, _ = QFileDialog.getSaveFileName(self, "Salvar PDF do catálogo", suggested, "PDF (*.pdf)")
        if not output_file:
            return
        output_path = Path(output_file)
        if output_path.suffix.lower() != ".pdf":
            output_path = output_path.with_suffix(".pdf")

        self._pdf_generating = True
        self.statusBar().showMessage("Gerando PDF em segundo plano... a AXION continuará respondendo.")

        self._pdf_thread = QThread(self)
        self._pdf_worker = PdfExportWorker(self.controller, self.current_workspace, self.current_project_path, output_path)
        self._pdf_worker.moveToThread(self._pdf_thread)

        self._pdf_thread.started.connect(self._pdf_worker.run)
        self._pdf_worker.finished.connect(self._on_pdf_finished)
        self._pdf_worker.failed.connect(self._on_pdf_failed)
        self._pdf_worker.finished.connect(self._pdf_thread.quit)
        self._pdf_worker.failed.connect(self._pdf_thread.quit)
        self._pdf_thread.finished.connect(self._pdf_thread.deleteLater)
        self._pdf_thread.finished.connect(self._clear_pdf_worker)
        self._pdf_thread.start()

    @Slot(object)
    def _on_pdf_finished(self, output_path: object) -> None:
        self._pdf_generating = False
        self.statusBar().showMessage("PDF gerado com sucesso.", 7000)
        QMessageBox.information(self, "PDF Gerado", f"Catálogo exportado com sucesso:\n\n{output_path}")

    @Slot(str)
    def _on_pdf_failed(self, error: str) -> None:
        self._pdf_generating = False
        self.statusBar().showMessage("Falha ao gerar PDF.", 7000)
        QMessageBox.critical(self, "Erro", f"Não foi possível gerar o PDF.\n\n{error}")

    @Slot()
    def _clear_pdf_worker(self) -> None:
        self._pdf_worker = None
        self._pdf_thread = None
