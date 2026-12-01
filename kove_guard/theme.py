"""Restrained Light Ceramic & Kove Orange design system and reusable widgets."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QCheckBox

APP_STYLESHEET = """
QWidget {
    font-family: "Segoe UI";
    color: #141416;
}

QWidget#livingNotchRoot {
    background: transparent;
}

QLabel {
    background: transparent;
}

QLabel#notchName {
    color: #141416;
    font-size: 13px;
    font-weight: 700;
}

QLabel#notchStatus {
    color: #71717A;
    font-size: 11px;
    font-weight: 600;
}

QLabel#heroHeadline {
    color: #141416;
    font-size: 17px;
    font-weight: 700;
}

QLabel#heroSubline {
    color: #71717A;
    font-size: 12px;
}

QLabel#rowTitle {
    color: #18181B;
    font-size: 12px;
    font-weight: 600;
}

QLabel#rowValue {
    color: #F05A1F;
    font-size: 12px;
    font-weight: 700;
}

QLabel#mutedCaption {
    color: #8A8A93;
    font-size: 11px;
}

QFrame#hairline {
    background-color: #EFECE7;
    border: none;
    min-height: 1px;
    max-height: 1px;
}

QFrame#segTrack {
    background-color: #F4F2EE;
    border: none;
    border-radius: 10px;
}

QPushButton#segBtn {
    background-color: transparent;
    color: #71717A;
    border: none;
    border-radius: 8px;
    padding: 5px 6px;
    font-size: 12px;
    font-weight: 600;
}

QPushButton#segBtn:hover {
    color: #141416;
}

QPushButton#segBtn:checked {
    background-color: #FFFFFF;
    color: #F05A1F;
    border: 1px solid #E8E4DC;
}

QPushButton#pillBtn {
    background-color: #F4F2EE;
    color: #18181B;
    border: 1px solid #ECE8E1;
    border-radius: 9px;
    padding: 7px 12px;
    font-size: 12px;
    font-weight: 600;
}

QPushButton#pillBtn:hover {
    background-color: #FFF3EE;
    color: #F05A1F;
    border: 1px solid #FBD3C2;
}

QPushButton#pillBtn:pressed {
    background-color: #FDE5DB;
}

QPushButton#pillPrimaryBtn {
    background-color: #F05A1F;
    color: #FFFFFF;
    border: none;
    border-radius: 9px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 600;
}

QPushButton#pillPrimaryBtn:hover {
    background-color: #FF6B30;
}

QPushButton#pillPrimaryBtn:pressed {
    background-color: #D64912;
}

QPushButton#linkBtn {
    background-color: transparent;
    color: #71717A;
    border: none;
    padding: 2px 4px;
    font-size: 11px;
    font-weight: 600;
}

QPushButton#linkBtn:hover {
    color: #F05A1F;
}

QPushButton#iconBtn {
    background-color: #F4F2EE;
    color: #18181B;
    border: none;
    border-radius: 13px;
    font-size: 12px;
    font-weight: 700;
}

QPushButton#iconBtn:hover {
    background-color: #FFF3EE;
    color: #F05A1F;
}

QPushButton#iconDangerBtn {
    background-color: #FFF1F2;
    color: #E11D48;
    border: none;
    border-radius: 13px;
    font-size: 12px;
    font-weight: 700;
}

QPushButton#iconDangerBtn:hover {
    background-color: #E11D48;
    color: #FFFFFF;
}

QSlider::groove:horizontal {
    height: 4px;
    background: #EAE6DF;
    border-radius: 2px;
}

QSlider::sub-page:horizontal {
    background: #F05A1F;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #FFFFFF;
    border: 2px solid #F05A1F;
    width: 12px;
    height: 12px;
    margin: -5px 0;
    border-radius: 7px;
}

QProgressBar#gazeBar {
    background-color: #F4F2EE;
    border: none;
    border-radius: 2px;
    min-height: 4px;
    max-height: 4px;
}

QProgressBar#gazeBar::chunk {
    background-color: #F05A1F;
    border-radius: 2px;
}

QProgressBar#gazeBar[threat="true"]::chunk {
    background-color: #E11D48;
}

QScrollArea {
    border: none;
    background-color: transparent;
}

QScrollBar:vertical {
    background: transparent;
    width: 5px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: #DCD7CE;
    border-radius: 2px;
    min-height: 24px;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QMenu {
    background-color: #FFFFFF;
    color: #141416;
    border: 1px solid #EAE6DF;
    padding: 5px;
    border-radius: 10px;
}

QMenu::item {
    padding: 6px 16px;
    border-radius: 6px;
    font-size: 12px;
}

QMenu::item:selected {
    background-color: #F05A1F;
    color: #FFFFFF;
}

QMenu::separator {
    height: 1px;
    background: #EFECE7;
    margin: 4px 8px;
}
"""


class ToggleSwitch(QCheckBox):
    """Minimal pill toggle switch in Pure White & Kove Orange."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(40, 22)

    def sizeHint(self) -> QSize:
        return QSize(40, 22)

    def hitButton(self, pos) -> bool:
        return self.rect().contains(pos)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        if not self.isEnabled():
            track_color = QColor("#F4F2EE")
        elif self.isChecked():
            track_color = QColor("#F05A1F")
        else:
            track_color = QColor("#E4E1DA")

        painter.setPen(Qt.NoPen)
        painter.setBrush(track_color)
        painter.drawRoundedRect(rect, rect.height() / 2.0, rect.height() / 2.0)

        knob_d = rect.height() - 4.0
        knob_x = rect.right() - knob_d - 2.0 if self.isChecked() else rect.left() + 2.0
        knob_y = rect.top() + 2.0
        painter.setPen(QPen(QColor(0, 0, 0, 22), 0.8))
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QRectF(knob_x, knob_y, knob_d, knob_d))
