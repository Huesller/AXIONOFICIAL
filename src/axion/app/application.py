import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from axion.ui.main_window import MainWindow
from axion.ui.splash.splash_screen import SplashScreen
from axion.ui.theme.axion_theme import apply_axion_theme
from axion.application.bootstrap import register_default_providers
from axion.utils.logger import configure_logging


def run_application() -> int:
    configure_logging()
    register_default_providers()
    app = QApplication(sys.argv)
    app.setApplicationName("AXION")
    app.setOrganizationName("AXION SISTEMAS LTDA")
    icon_path = Path(__file__).resolve().parents[1] / "assets" / "logo" / "axion_mark.png"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    apply_axion_theme(app)

    window = MainWindow()
    splash = SplashScreen()

    def open_dashboard() -> None:
        splash.close()
        window.showMaximized()

    splash.finished.connect(open_dashboard)
    splash.start()

    return app.exec()
