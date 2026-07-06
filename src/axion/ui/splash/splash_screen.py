from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QWidget


class SplashScreen(QWidget):
    """Lightweight AXION boot sequence using only the official logo asset."""

    finished = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.SplashScreen)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setObjectName("axionBootWindow")
        self.setStyleSheet("QWidget#axionBootWindow { background: #000000; }")
        self.setFixedSize(920, 560)
        self._animations: list[QPropertyAnimation] = []
        self._logo = QLabel(self)
        self._logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._logo.setScaledContents(True)
        self._logo_pixmap = self._load_logo()
        if not self._logo_pixmap.isNull():
            self._logo.setPixmap(self._logo_pixmap)
        self._place_logo(scale=0.92)

    def start(self) -> None:
        self._center_on_screen()
        self.setWindowOpacity(0.0)
        self._place_logo(scale=0.92)
        self.show()
        self._animate_property(self, b"windowOpacity", 0.0, 1.0, 260, curve=QEasingCurve.Type.OutCubic)
        QTimer.singleShot(180, lambda: self._animate_logo(0.92, 1.0, 620))
        QTimer.singleShot(1320, self._fade_out_boot)
        QTimer.singleShot(1660, self._finish)

    def resizeEvent(self, event) -> None:  # noqa: N802
        self._place_logo(scale=1.0)
        super().resizeEvent(event)

    def _finish(self) -> None:
        self.finished.emit()

    def _fade_out_boot(self) -> None:
        self._animate_property(self, b"windowOpacity", self.windowOpacity(), 0.0, 300)

    def _center_on_screen(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        width = min(920, max(680, int(available.width() * 0.66)))
        height = min(560, max(420, int(available.height() * 0.58)))
        self.setFixedSize(width, height)
        self.move(
            available.x() + (available.width() - width) // 2,
            available.y() + (available.height() - height) // 2,
        )

    def _load_logo(self) -> QPixmap:
        logo_dir = Path(__file__).resolve().parents[2] / "assets" / "logo"
        official_path = logo_dir / "axion_logo_official.png"
        fallback_path = logo_dir / "axion_logo.png"
        path = official_path if official_path.exists() else fallback_path
        return QPixmap(str(path)) if path.exists() else QPixmap()

    def _target_logo_rect(self, scale: float):
        max_width = int(self.width() * 0.58 * scale)
        max_height = int(self.height() * 0.42 * scale)
        if self._logo_pixmap.isNull():
            width = max_width
            height = max_height
        else:
            size = self._logo_pixmap.size()
            size.scale(max_width, max_height, Qt.AspectRatioMode.KeepAspectRatio)
            width = size.width()
            height = size.height()
        return (
            (self.width() - width) // 2,
            (self.height() - height) // 2,
            width,
            height,
        )

    def _place_logo(self, scale: float) -> None:
        self._logo.setGeometry(*self._target_logo_rect(scale))

    def _animate_logo(self, start_scale: float, end_scale: float, duration: int) -> None:
        from PySide6.QtCore import QRect

        start = QRect(*self._target_logo_rect(start_scale))
        end = QRect(*self._target_logo_rect(end_scale))
        self._animate_property(self._logo, b"geometry", start, end, duration, curve=QEasingCurve.Type.OutCubic)

    def _animate_property(
        self,
        target,
        prop: bytes,
        start,
        end,
        duration: int,
        curve: QEasingCurve.Type = QEasingCurve.Type.InOutCubic,
    ) -> None:
        animation = QPropertyAnimation(target, prop, self)
        animation.setDuration(duration)
        animation.setStartValue(start)
        animation.setEndValue(end)
        animation.setEasingCurve(curve)
        animation.finished.connect(lambda: self._animations.remove(animation) if animation in self._animations else None)
        self._animations.append(animation)
        animation.start()
