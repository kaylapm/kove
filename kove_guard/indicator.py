"""Floating on-screen active camera indicator pill."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from kove_guard.decision import GuardState


class CameraIndicator(QWidget):
    """Small floating pill showing active webcam monitoring status."""

    toggle_requested = Signal()
    hide_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._dot_color = QColor("#22C55E")

        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(26, 6, 8, 6)
        layout.setSpacing(8)

        self._label_btn = QPushButton("Kove Guard • Kamera Aktif")
        self._label_btn.setFlat(True)
        self._label_btn.setCursor(Qt.PointingHandCursor)
        self._label_btn.setStyleSheet(
            "QPushButton { color: #F8FAFC; font-family: 'Segoe UI'; font-size: 11px; "
            "font-weight: 600; border: none; background: transparent; padding: 0; }"
        )
        self._label_btn.clicked.connect(self.toggle_requested.emit)
        layout.addWidget(self._label_btn)

        self._close_btn = QPushButton("×")
        self._close_btn.setFixedSize(18, 18)
        self._close_btn.setCursor(Qt.PointingHandCursor)
        self._close_btn.setToolTip("Sembunyikan indikator")
        self._close_btn.setStyleSheet(
            "QPushButton { color: #94A3B8; font-size: 13px; font-weight: bold; "
            "border: none; border-radius: 9px; background: rgba(255,255,255,0.08); }"
            "QPushButton:hover { color: #FFFFFF; background: rgba(255,255,255,0.18); }"
        )
        self._close_btn.clicked.connect(self.hide_requested.emit)
        layout.addWidget(self._close_btn)

        self.set_state(GuardState.SAFE, camera_status="ACTIVE")
        self._reposition()

    def _reposition(self) -> None:
        self.adjustSize()
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        x = geo.right() - self.width() - 16
        y = geo.top() + 14
        self.move(x, y)

    def set_state(self, state: GuardState, camera_status: str = "ACTIVE") -> None:
        """Update pill dot color and label to match current camera and threat state."""
        if camera_status == "CAMERA_BUSY":
            self._dot_color = QColor("#94A3B8")
            text = "Kove Guard • Kamera Sibuk"
        elif state in (GuardState.PAUSED, GuardState.DISABLED):
            self._dot_color = QColor("#F59E0B")
            text = "Kove Guard • Dijeda"
        elif camera_status == "SLEEPING":
            self._dot_color = QColor("#38BDF8")
            text = "Kove Guard • Hemat Daya"
        elif state == GuardState.THREAT:
            self._dot_color = QColor("#EF4444")
            text = "Kove Guard • Pengintip!"
        elif state == GuardState.WARNING:
            self._dot_color = QColor("#F97316")
            text = "Kove Guard • Mengawasi..."
        else:
            self._dot_color = QColor("#22C55E")
            text = "Kove Guard • Kamera Aktif"

        if self._label_btn.text() != text:
            self._label_btn.setText(text)
            self._reposition()
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(1, 1, -1, -1)

        painter.setPen(QColor(255, 255, 255, 35))
        painter.setBrush(QColor(15, 23, 42, 215))
        painter.drawRoundedRect(rect, 14, 14)

        painter.setPen(Qt.NoPen)
        painter.setBrush(self._dot_color)
        dot_y = (self.height() - 8) // 2
        painter.drawEllipse(11, dot_y, 8, 8)
