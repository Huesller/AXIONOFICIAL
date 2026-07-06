from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from axion.config.settings import SETTINGS
from pathlib import Path


class DashboardView(QWidget):
    create_project_requested = Signal(str, str)
    import_client_package_requested = Signal()
    generate_catalog_requested = Signal()
    open_picker_requested = Signal()
    open_project_requested = Signal(str)
    delete_project_requested = Signal(str)
    settings_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("dashboardRoot")
        self.recent_container = QVBoxLayout()
        self.recent_scroll: QScrollArea | None = None
        self.project_name_input = QLineEdit()
        self.client_name_input = QLineEdit()
        self._projects: list[dict] = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._sidebar())
        root.addWidget(self._main_area(), stretch=1)

    def _sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("dashboardSidebar")
        sidebar.setFixedWidth(236)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(28, 30, 24, 24)
        layout.setSpacing(12)

        logo = QLabel()
        logo.setObjectName("sidebarLogo")
        logo.setFixedSize(178, 116)
        logo.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        logo_path = Path(__file__).resolve().parents[2] / "assets" / "logo" / "axion_logo.png"
        if logo_path.exists():
            logo.setPixmap(QPixmap(str(logo_path)).scaled(158, 104, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            logo.setText("AXION")

        divider_top = QFrame()
        divider_top.setObjectName("sidebarDivider")
        divider_top.setFixedHeight(1)

        layout.addWidget(logo)
        layout.addWidget(divider_top)
        layout.addSpacing(18)

        nav = [
            ("Dashboard", self._scroll_top),
            ("Projetos", self._scroll_recent),
            ("Biblioteca", self.generate_catalog_requested.emit),
            ("Configurações", self.settings_requested.emit),
        ]
        for index, (text, action) in enumerate(nav):
            item = QPushButton(text)
            item.setObjectName("sidebarNavButton")
            item.setProperty("active", index == 0)
            item.clicked.connect(action)
            layout.addWidget(item)

        layout.addStretch()
        divider_bottom = QFrame()
        divider_bottom.setObjectName("sidebarDivider")
        divider_bottom.setFixedHeight(1)
        layout.addWidget(divider_bottom)
        build = QLabel(f"BUILD {SETTINGS.build}")
        build.setObjectName("sidebarBuild")
        layout.addWidget(build)
        return sidebar

    def _main_area(self) -> QWidget:
        area = QWidget()
        area.setObjectName("dashboardMain")
        root = QVBoxLayout(area)
        root.setContentsMargins(0, 0, 0, 0)

        content = QWidget()
        content.setObjectName("dashboardMain")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(56, 30, 56, 30)
        content_layout.setSpacing(0)
        content_layout.addStretch(1)
        content_layout.addWidget(self._hub(), alignment=Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        content_layout.addStretch(1)
        self.scroll = None
        root.addWidget(content)
        return area

    def _hub(self) -> QFrame:
        hub = QFrame()
        hub.setObjectName("dashboardHub")
        hub.setMinimumWidth(720)
        hub.setMaximumWidth(860)
        hub.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        layout = QVBoxLayout(hub)
        layout.setContentsMargins(48, 18, 48, 18)
        layout.setSpacing(12)

        hero_logo = QLabel()
        hero_logo.setObjectName("dashboardHeroLogo")
        hero_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_logo.setFixedHeight(150)
        logo_path = Path(__file__).resolve().parents[2] / "assets" / "logo" / "axion_logo.png"
        if logo_path.exists():
            hero_logo.setPixmap(QPixmap(str(logo_path)).scaled(214, 144, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            hero_logo.setText("AXION")

        title = QLabel("AXION")
        title.setObjectName("brandTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setFixedHeight(54)

        subtitle = QLabel("Organize. Transforme. Publique.")
        subtitle.setObjectName("dashboardSubtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setFixedHeight(42)

        layout.addWidget(hero_logo)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(self._divider())

        self.continue_button = QPushButton("Abrir projeto")
        self.continue_button.setObjectName("continueProjectButton")
        self.continue_button.clicked.connect(self._open_first_project)
        layout.addWidget(self.continue_button)

        action_row = QHBoxLayout()
        action_row.setSpacing(10)
        new_btn = QPushButton("+ Novo Projeto")
        new_btn.setObjectName("primaryButton")
        new_btn.clicked.connect(self._emit_create_project)
        generate_btn = QPushButton("Gerar Catálogo")
        generate_btn.setObjectName("secondaryButton")
        generate_btn.clicked.connect(self.generate_catalog_requested.emit)
        import_btn = QPushButton("Importar Pacote")
        import_btn.setObjectName("secondaryButton")
        import_btn.clicked.connect(self.import_client_package_requested.emit)
        action_row.addWidget(new_btn)
        action_row.addWidget(generate_btn)
        action_row.addWidget(import_btn)
        layout.addLayout(action_row)

        self.project_name_input.setPlaceholderText("Nome do novo projeto")
        self.client_name_input.setPlaceholderText("Cliente / marca")
        input_row = QHBoxLayout()
        input_row.setSpacing(12)
        input_row.addWidget(self.project_name_input)
        input_row.addWidget(self.client_name_input)
        layout.addLayout(input_row)

        open_btn = QPushButton("Abrir projeto existente")
        open_btn.setObjectName("ghostButton")
        open_btn.clicked.connect(self.open_picker_requested.emit)
        layout.addWidget(open_btn)

        layout.addWidget(self._divider())
        self.recent_title = QLabel("Projetos Recentes")
        self.recent_title.setObjectName("sectionTitle")
        layout.addWidget(self.recent_title)

        recent_box = QWidget()
        recent_box.setObjectName("recentProjectsBox")
        self.recent_container.setContentsMargins(0, 0, 0, 0)
        self.recent_container.setSpacing(6)
        recent_box.setLayout(self.recent_container)
        self.recent_scroll = QScrollArea()
        self.recent_scroll.setWidgetResizable(True)
        self.recent_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.recent_scroll.setFixedHeight(88)
        self.recent_scroll.setObjectName("recentProjectsScroll")
        self.recent_scroll.setWidget(recent_box)
        layout.addWidget(self.recent_scroll)

        footer = QLabel("Organize. Transforme. Publique.")
        footer.setObjectName("panelText")
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer.setFixedHeight(26)
        layout.addWidget(footer)
        return hub

    def _divider(self) -> QFrame:
        line = QFrame()
        line.setObjectName("hubDivider")
        line.setFixedHeight(1)
        return line

    def refresh_recent_projects(self, projects: list[dict]) -> None:
        self._projects = projects or []
        while self.recent_container.count():
            item = self.recent_container.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        if self._projects:
            first_name = self._projects[0].get("name") or "BASE_MESTRE_Z_AUTOMOTIVA"
            self.continue_button.setText(first_name)
        else:
            self.continue_button.setText("Abrir projeto")

        if not self._projects:
            empty = QLabel("Nenhum projeto recente encontrado.")
            empty.setObjectName("emptyState")
            self.recent_container.addWidget(empty)
            return

        for project in self._projects[:18]:
            name = project.get("name", "Projeto")
            client = project.get("client_name", "")
            label = f"{name}  —  {client}" if client else name
            row = QFrame()
            row.setObjectName("recentProjectRow")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(8)
            button = QPushButton(label)
            button.setObjectName("recentProjectButton")
            button.clicked.connect(lambda checked=False, p=project: self.open_project_requested.emit(p.get("path", "")))
            delete_btn = QPushButton("Excluir")
            delete_btn.setObjectName("dangerButton")
            delete_btn.setFixedWidth(86)
            delete_btn.clicked.connect(lambda checked=False, p=project: self.delete_project_requested.emit(p.get("path", "")))
            row_layout.addWidget(button, stretch=1)
            row_layout.addWidget(delete_btn)
            self.recent_container.addWidget(row)

    def _scroll_top(self) -> None:
        if self.recent_scroll:
            self.recent_scroll.verticalScrollBar().setValue(0)

    def _scroll_recent(self) -> None:
        if self.recent_scroll:
            self.recent_scroll.setFocus()

    def _open_first_project(self) -> None:
        if self._projects:
            self.open_project_requested.emit(self._projects[0].get("path", ""))
        else:
            self.open_picker_requested.emit()

    def _emit_create_project(self) -> None:
        name = self.project_name_input.text().strip() or "Novo Projeto"
        client = self.client_name_input.text().strip()
        self.create_project_requested.emit(name, client)
