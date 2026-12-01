"""Unified modern desktop UI for Kove Guard AI."""

from __future__ import annotations

import cv2
import numpy as np
from PySide6.QtCore import QEvent, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from kove_guard.config import AppConfig
from kove_guard.decision import DecisionSnapshot, GuardState
from kove_guard.detector import FrameAnalysis
from kove_guard.theme import ToggleSwitch


def _build_brand_pixmap(size: int = 34) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)

    s = float(size)
    shield = QPolygonF(
        [
            QPointF(s * 0.50, s * 0.08),
            QPointF(s * 0.86, s * 0.22),
            QPointF(s * 0.80, s * 0.58),
            QPointF(s * 0.50, s * 0.92),
            QPointF(s * 0.20, s * 0.58),
            QPointF(s * 0.14, s * 0.22),
        ]
    )
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#D96B38"))
    painter.drawPolygon(shield)

    painter.setBrush(QColor("#FFFFFF"))
    painter.drawEllipse(QPointF(s * 0.50, s * 0.48), s * 0.12, s * 0.12)
    painter.end()
    return pixmap


class _ClickablePowerCard(QFrame):
    """Selectable power preset card emitting its mode key when clicked."""

    clicked = Signal(str)

    def __init__(self, mode_key: str, title: str, badge: str, description: str) -> None:
        super().__init__()
        self.mode_key = mode_key
        self.setObjectName("powerCard")
        self.setProperty("selected", "false")
        self.setCursor(Qt.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        header = QHBoxLayout()
        title_lbl = QLabel(title)
        title_lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #F8FAFC;")
        header.addWidget(title_lbl)
        header.addStretch()

        if badge:
            badge_lbl = QLabel(badge)
            badge_lbl.setStyleSheet(
                "background-color: rgba(217, 107, 56, 0.20); color: #FDBA8C; "
                "border-radius: 6px; padding: 2px 8px; font-size: 10px; font-weight: 700;"
            )
            header.addWidget(badge_lbl)
        layout.addLayout(header)

        desc_lbl = QLabel(description)
        desc_lbl.setWordWrap(True)
        desc_lbl.setStyleSheet("color: #94A3B8; font-size: 12px;")
        layout.addWidget(desc_lbl)

    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", "true" if selected else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.mode_key)
        super().mousePressEvent(event)


class MainWindow(QMainWindow):
    """Unified Kove Guard AI desktop control center."""

    toggle_protection_requested = Signal()
    pause_requested = Signal(int)
    resume_requested = Signal()
    test_blur_requested = Signal()
    config_saved = Signal(object)  # AppConfig
    live_monitor_active_changed = Signal(bool)
    quit_requested = Signal()
    minimized_to_tray = Signal()

    def __init__(self, cfg: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Kove Guard AI — Privasi Layar On-Device")
        self.resize(980, 640)
        self.setMinimumSize(860, 560)

        self._cfg = cfg.normalized()
        self._force_close = False
        self._last_live_active = False
        self._selected_power_mode = self._cfg.power_mode

        central = QWidget()
        central.setObjectName("mainCanvas")
        self.setCentralWidget(central)

        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_sidebar())

        self._stack = QStackedWidget()
        self._stack.addWidget(self._build_dashboard_tab())
        self._stack.addWidget(self._build_live_monitor_tab())
        self._stack.addWidget(self._build_power_tab())
        self._stack.addWidget(self._build_settings_tab())
        self._stack.currentChanged.connect(self._on_tab_changed)
        root.addWidget(self._stack, stretch=1)

        self.load_config(self._cfg)
        self.select_tab(0)

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(226)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 20, 16, 18)
        layout.setSpacing(8)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(_build_brand_pixmap(34))
        brand_row.addWidget(logo)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        title = QLabel("Kove Guard AI")
        title.setObjectName("brandTitle")
        subtitle = QLabel("Privasi Layar On-Device")
        subtitle.setObjectName("brandSubtitle")
        brand_text.addWidget(title)
        brand_text.addWidget(subtitle)
        brand_row.addLayout(brand_text)
        brand_row.addStretch()
        layout.addLayout(brand_row)

        layout.addSpacing(16)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_buttons: list[QPushButton] = []

        nav_items = [
            ("Beranda", 0),
            ("Live Monitor", 1),
            ("Mode Daya", 2),
            ("Pengaturan", 3),
        ]
        for label, idx in nav_items:
            btn = QPushButton(label)
            btn.setObjectName("navButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, i=idx: self.select_tab(i))
            self._nav_group.addButton(btn, idx)
            self._nav_buttons.append(btn)
            layout.addWidget(btn)

        layout.addStretch()

        privacy_badge = QLabel("● 100% Lokal · Tanpa Internet")
        privacy_badge.setObjectName("privacyBadge")
        privacy_badge.setAlignment(Qt.AlignCenter)
        layout.addWidget(privacy_badge)

        layout.addSpacing(4)

        hide_btn = QPushButton("Minimalkan ke Tray")
        hide_btn.setObjectName("secondaryButton")
        hide_btn.setCursor(Qt.PointingHandCursor)
        hide_btn.clicked.connect(self._minimize_to_tray)
        layout.addWidget(hide_btn)

        quit_btn = QPushButton("Keluar Aplikasi")
        quit_btn.setObjectName("dangerButton")
        quit_btn.setCursor(Qt.PointingHandCursor)
        quit_btn.clicked.connect(self.quit_requested.emit)
        layout.addWidget(quit_btn)

        return sidebar

    @staticmethod
    def _make_card(object_name: str = "card") -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName(object_name)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        return card, layout

    def _make_metric_card(self, title: str, initial_value: str) -> tuple[QFrame, QLabel]:
        card, layout = self._make_card("metricCard")
        layout.setSpacing(6)
        title_lbl = QLabel(title)
        title_lbl.setObjectName("metricTitle")
        val_lbl = QLabel(initial_value)
        val_lbl.setObjectName("metricValue")
        val_lbl.setWordWrap(True)
        layout.addWidget(title_lbl)
        layout.addWidget(val_lbl)
        return card, val_lbl

    def _build_dashboard_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(26, 24, 26, 22)
        layout.setSpacing(16)

        header = QVBoxLayout()
        header.setSpacing(3)
        title = QLabel("Beranda Proteksi")
        title.setObjectName("pageTitle")
        sub = QLabel("Pantau status kamera, efisiensi daya, dan kontrol cepat Kove Guard AI.")
        sub.setObjectName("pageSubtitle")
        header.addWidget(title)
        header.addWidget(sub)
        layout.addLayout(header)

        # Hero Protection Card
        hero, hero_layout = self._make_card("heroCard")
        hero_row = QHBoxLayout()
        hero_row.setSpacing(14)

        self._hero_dot = QLabel("●")
        self._hero_dot.setStyleSheet("font-size: 22px; color: #22C55E;")
        hero_row.addWidget(self._hero_dot, alignment=Qt.AlignTop)

        hero_text_col = QVBoxLayout()
        hero_text_col.setSpacing(4)
        self._hero_title = QLabel("Proteksi Aktif")
        self._hero_title.setStyleSheet("font-size: 18px; font-weight: 700; color: #F8FAFC;")
        self._hero_desc = QLabel(
            "Kamera memantau secara lokal di RAM. Layar otomatis di-blur jika pengintip menatap > 1 detik."
        )
        self._hero_desc.setWordWrap(True)
        self._hero_desc.setObjectName("mutedLabel")
        hero_text_col.addWidget(self._hero_title)
        hero_text_col.addWidget(self._hero_desc)
        hero_row.addLayout(hero_text_col, stretch=1)

        self._hero_switch = ToggleSwitch()
        self._hero_switch.clicked.connect(self._on_hero_switch_clicked)
        hero_row.addWidget(self._hero_switch, alignment=Qt.AlignVCenter)
        hero_layout.addLayout(hero_row)
        layout.addWidget(hero)

        # 2x2 Metric Grid
        grid = QGridLayout()
        grid.setSpacing(12)
        cam_card, self._metric_cam = self._make_metric_card("STATUS KAMERA", "Aktif")
        power_card, self._metric_power = self._make_metric_card("MODE DAYA", "Adaptif · Eco 2 FPS")
        faces_card, self._metric_faces = self._make_metric_card("WAJAH TERDETEKSI", "0 wajah")
        blur_card, self._metric_blurs = self._make_metric_card("BLUR TERPICU (SESI INI)", "0 kali")
        grid.addWidget(cam_card, 0, 0)
        grid.addWidget(power_card, 0, 1)
        grid.addWidget(faces_card, 1, 0)
        grid.addWidget(blur_card, 1, 1)
        layout.addLayout(grid)

        # Quick Actions Card
        actions_card, actions_layout = self._make_card("card")
        actions_title = QLabel("Aksi Cepat")
        actions_title.setObjectName("sectionTitle")
        actions_layout.addWidget(actions_title)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        pause_15 = QPushButton("Jeda 15 Menit")
        pause_15.setObjectName("secondaryButton")
        pause_15.setCursor(Qt.PointingHandCursor)
        pause_15.clicked.connect(lambda: self.pause_requested.emit(15))
        btn_row.addWidget(pause_15)

        pause_60 = QPushButton("Jeda 1 Jam")
        pause_60.setObjectName("secondaryButton")
        pause_60.setCursor(Qt.PointingHandCursor)
        pause_60.clicked.connect(lambda: self.pause_requested.emit(60))
        btn_row.addWidget(pause_60)

        test_blur = QPushButton("Tes Blur (3 dtk)")
        test_blur.setObjectName("secondaryButton")
        test_blur.setCursor(Qt.PointingHandCursor)
        test_blur.clicked.connect(self.test_blur_requested.emit)
        btn_row.addWidget(test_blur)

        open_live = QPushButton("Buka Live Monitor")
        open_live.setObjectName("primaryButton")
        open_live.setCursor(Qt.PointingHandCursor)
        open_live.clicked.connect(lambda: self.select_tab(1))
        btn_row.addWidget(open_live)

        actions_layout.addLayout(btn_row)
        layout.addWidget(actions_card)

        hint = QLabel(
            "Pintasan cepat: tekan Ctrl + Alt + K kapan saja untuk mengaktifkan atau menjeda proteksi."
        )
        hint.setObjectName("mutedLabel")
        layout.addWidget(hint)
        layout.addStretch()
        return page

    def _build_live_monitor_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(26, 24, 26, 22)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("Live Monitor & Kalibrasi")
        title.setObjectName("pageTitle")
        sub = QLabel(
            "Pratinjau kamera aktif hanya saat tab ini dibuka agar baterai tetap hemat."
        )
        sub.setObjectName("pageSubtitle")
        title_col.addWidget(title)
        title_col.addWidget(sub)
        header.addLayout(title_col)
        header.addStretch()

        self._live_faces_badge = QLabel("Wajah: 0")
        self._live_faces_badge.setStyleSheet(
            "background-color: #1B1F2B; border: 1px solid #2A3040; border-radius: 8px; "
            "padding: 6px 12px; font-weight: 600; color: #E2E8F0;"
        )
        header.addWidget(self._live_faces_badge)
        layout.addLayout(header)

        viewport_card, vp_layout = self._make_card("card")
        vp_layout.setContentsMargins(10, 10, 10, 10)
        self._video_label = QLabel("Membuka kamera...\nPastikan proteksi sedang aktif.")
        self._video_label.setAlignment(Qt.AlignCenter)
        self._video_label.setMinimumSize(600, 360)
        self._video_label.setStyleSheet(
            "background-color: #0B0D12; color: #94A3B8; border-radius: 10px; font-size: 13px;"
        )
        vp_layout.addWidget(self._video_label, stretch=1)
        layout.addWidget(viewport_card, stretch=1)

        footer_card, footer_layout = self._make_card("card")
        footer_layout.setContentsMargins(16, 12, 16, 12)
        footer_row = QHBoxLayout()
        footer_row.setSpacing(14)

        self._live_status_label = QLabel("Status: SAFE")
        self._live_status_label.setStyleSheet("font-weight: 700; color: #F8FAFC;")
        footer_row.addWidget(self._live_status_label)

        self._live_progress = QProgressBar()
        self._live_progress.setRange(0, 100)
        self._live_progress.setValue(0)
        self._live_progress.setFormat("Durasi Tatapan: 0.00s")
        self._live_progress.setFixedWidth(220)
        footer_row.addWidget(self._live_progress)

        footer_row.addStretch()

        strict_lbl = QLabel("Mode Ketat")
        strict_lbl.setStyleSheet("font-weight: 600; color: #E2E8F0;")
        footer_row.addWidget(strict_lbl)

        self._live_strict_switch = ToggleSwitch()
        self._live_strict_switch.clicked.connect(self._on_live_strict_toggled)
        footer_row.addWidget(self._live_strict_switch)

        footer_layout.addLayout(footer_row)
        layout.addWidget(footer_card)
        return page

    def _build_power_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(26, 24, 26, 22)
        layout.setSpacing(14)

        title = QLabel("Mode Daya & Baterai")
        title.setObjectName("pageTitle")
        sub = QLabel("Atur keseimbangan antara kecepatan respons deteksi dan keawetan baterai.")
        sub.setObjectName("pageSubtitle")
        layout.addWidget(title)
        layout.addWidget(sub)

        banner, banner_layout = self._make_card("infoBanner")
        banner_layout.setContentsMargins(14, 12, 14, 12)
        banner_lbl = QLabel(
            "Kenapa bukan nyala tiap 2 menit sekali? Jika kamera tidur 2 menit, pengintip yang melirik 10–30 detik "
            "bisa lolos tanpa terdeteksi. Mode Adaptif menjaga deteksi tetap responsif (~1.5 detik) sambil memangkas "
            "beban CPU/baterai hingga ~80% saat hanya ada Anda."
        )
        banner_lbl.setWordWrap(True)
        banner_lbl.setStyleSheet("color: #FDE6D8; font-size: 12px;")
        banner_layout.addWidget(banner_lbl)
        layout.addWidget(banner)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)
        self._power_cards: dict[str, _ClickablePowerCard] = {}

        presets = [
            (
                "adaptive",
                "Adaptif",
                "DISARANKAN",
                "Berjalan di 2 FPS ringan saat sendirian (tanpa FaceMesh berat), lalu otomatis naik ke 10 FPS saat wajah ke-2 muncul.",
            ),
            (
                "performance",
                "Performa Tinggi",
                "",
                "Selalu memindai di target FPS penuh (10 FPS) untuk respons tercepat di ruang publik yang sangat ramai.",
            ),
            (
                "interval",
                "Hemat Ekstrem",
                "INTERVAL",
                "Kamera menyala 3 detik lalu mati total (lampu kamera padam) selama jeda interval. Cocok saat baterai menipis.",
            ),
        ]
        for key, card_title, badge, desc in presets:
            card = _ClickablePowerCard(key, card_title, badge, desc)
            card.clicked.connect(self._select_power_card)
            self._power_cards[key] = card
            cards_row.addWidget(card, stretch=1)
        layout.addLayout(cards_row)

        opts_card, opts_layout = self._make_card("card")
        form = QFormLayout()
        form.setSpacing(10)

        self._eco_fps_spin = QSpinBox()
        self._eco_fps_spin.setRange(1, 5)
        self._eco_fps_spin.setSuffix(" FPS")
        form.addRow("Kecepatan Eco (Mode Adaptif):", self._eco_fps_spin)

        self._interval_spin = QSpinBox()
        self._interval_spin.setRange(5, 120)
        self._interval_spin.setSuffix(" detik")
        form.addRow("Interval tidur kamera (Mode Hemat Ekstrem):", self._interval_spin)

        opts_layout.addLayout(form)

        save_row = QHBoxLayout()
        self._power_feedback = QLabel("")
        self._power_feedback.setStyleSheet("color: #4ADE80; font-weight: 600;")
        save_row.addWidget(self._power_feedback)
        save_row.addStretch()

        apply_btn = QPushButton("Terapkan Mode Daya")
        apply_btn.setObjectName("primaryButton")
        apply_btn.setCursor(Qt.PointingHandCursor)
        apply_btn.clicked.connect(self._on_apply_power)
        save_row.addWidget(apply_btn)
        opts_layout.addLayout(save_row)

        layout.addWidget(opts_card)
        layout.addStretch()
        return page

    def _build_settings_tab(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(26, 24, 26, 22)
        outer.setSpacing(12)

        title = QLabel("Pengaturan")
        title.setObjectName("pageTitle")
        sub = QLabel("Sesuaikan sensitivitas deteksi pengintip, tampilan blur, dan perilaku sistem.")
        sub.setObjectName("pageSubtitle")
        outer.addWidget(title)
        outer.addWidget(sub)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        content = QVBoxLayout(container)
        content.setContentsMargins(0, 0, 6, 0)
        content.setSpacing(12)

        # Card 1: Detection
        det_card, det_layout = self._make_card("card")
        det_lbl = QLabel("Deteksi & Sensitivitas")
        det_lbl.setObjectName("sectionTitle")
        det_layout.addWidget(det_lbl)
        det_form = QFormLayout()
        det_form.setSpacing(10)

        self._trigger_spin = QDoubleSpinBox()
        self._trigger_spin.setRange(0.3, 5.0)
        self._trigger_spin.setSingleStep(0.1)
        self._trigger_spin.setSuffix(" detik")
        det_form.addRow("Durasi pemicu ancaman:", self._trigger_spin)

        self._cooldown_spin = QDoubleSpinBox()
        self._cooldown_spin.setRange(0.2, 3.0)
        self._cooldown_spin.setSingleStep(0.1)
        self._cooldown_spin.setSuffix(" detik")
        det_form.addRow("Jeda hilang blur (cooldown):", self._cooldown_spin)

        self._yaw_spin = QDoubleSpinBox()
        self._yaw_spin.setRange(15.0, 60.0)
        self._yaw_spin.setSingleStep(1.0)
        self._yaw_spin.setSuffix(" °")
        det_form.addRow("Toleransi sudut horizontal (Yaw):", self._yaw_spin)

        self._pitch_spin = QDoubleSpinBox()
        self._pitch_spin.setRange(15.0, 50.0)
        self._pitch_spin.setSingleStep(1.0)
        self._pitch_spin.setSuffix(" °")
        det_form.addRow("Toleransi sudut vertikal (Pitch):", self._pitch_spin)

        self._settings_strict_switch = ToggleSwitch()
        det_form.addRow("Mode ketat (blur setiap ada wajah ke-2):", self._settings_strict_switch)
        det_layout.addLayout(det_form)
        content.addWidget(det_card)

        # Card 2: Overlay
        ov_card, ov_layout = self._make_card("card")
        ov_lbl = QLabel("Proteksi Layar")
        ov_lbl.setObjectName("sectionTitle")
        ov_layout.addWidget(ov_lbl)
        ov_form = QFormLayout()
        ov_form.setSpacing(10)

        self._mode_combo = QComboBox()
        self._mode_combo.addItem("Blur Layar (Frosted Glass)", "blur")
        self._mode_combo.addItem("Layar Gelap Penuh", "dark")
        ov_form.addRow("Mode proteksi layar:", self._mode_combo)

        blur_row = QHBoxLayout()
        self._blur_slider = QSlider(Qt.Horizontal)
        self._blur_slider.setRange(15, 75)
        self._blur_slider.setSingleStep(2)
        self._blur_val_lbl = QLabel("35")
        self._blur_val_lbl.setFixedWidth(28)
        self._blur_slider.valueChanged.connect(lambda v: self._blur_val_lbl.setText(str(v)))
        blur_row.addWidget(self._blur_slider, stretch=1)
        blur_row.addWidget(self._blur_val_lbl)
        ov_form.addRow("Kekuatan blur:", blur_row)

        self._indicator_switch = ToggleSwitch()
        ov_form.addRow("Tampilkan indikator kamera di layar:", self._indicator_switch)
        ov_layout.addLayout(ov_form)
        content.addWidget(ov_card)

        # Card 3: System & Camera
        sys_card, sys_layout = self._make_card("card")
        sys_lbl = QLabel("Sistem & Kamera")
        sys_lbl.setObjectName("sectionTitle")
        sys_layout.addWidget(sys_lbl)
        sys_form = QFormLayout()
        sys_form.setSpacing(10)

        self._fps_spin = QSpinBox()
        self._fps_spin.setRange(4, 20)
        self._fps_spin.setSuffix(" FPS")
        sys_form.addRow("Target FPS saat aktif/boost:", self._fps_spin)

        self._cam_spin = QSpinBox()
        self._cam_spin.setRange(0, 4)
        sys_form.addRow("Indeks kamera:", self._cam_spin)

        self._autostart_switch = ToggleSwitch()
        sys_form.addRow("Jalankan otomatis saat Windows mulai:", self._autostart_switch)
        sys_layout.addLayout(sys_form)
        content.addWidget(sys_card)
        content.addStretch()

        scroll.setWidget(container)
        outer.addWidget(scroll, stretch=1)

        footer = QHBoxLayout()
        self._settings_feedback = QLabel("")
        self._settings_feedback.setStyleSheet("color: #4ADE80; font-weight: 600;")
        footer.addWidget(self._settings_feedback)
        footer.addStretch()

        save_btn = QPushButton("Simpan Pengaturan")
        save_btn.setObjectName("primaryButton")
        save_btn.setCursor(Qt.PointingHandCursor)
        save_btn.clicked.connect(self._on_save_settings)
        footer.addWidget(save_btn)
        outer.addLayout(footer)
        return page

    def select_tab(self, index: int) -> None:
        clamped = max(0, min(self._stack.count() - 1, int(index)))
        self._stack.setCurrentIndex(clamped)
        for idx, btn in enumerate(self._nav_buttons):
            btn.setChecked(idx == clamped)
        self._sync_live_monitor_state()

    def _on_tab_changed(self, _index: int) -> None:
        self._sync_live_monitor_state()

    def _sync_live_monitor_state(self) -> None:
        active = self.isVisible() and not self.isMinimized() and self._stack.currentIndex() == 1
        if active != self._last_live_active:
            self._last_live_active = active
            self.live_monitor_active_changed.emit(active)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_live_monitor_state()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._sync_live_monitor_state()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.WindowStateChange:
            self._sync_live_monitor_state()

    def closeEvent(self, event) -> None:
        if self._force_close:
            self._last_live_active = False
            self.live_monitor_active_changed.emit(False)
            super().closeEvent(event)
            return
        event.ignore()
        self._minimize_to_tray()

    def _minimize_to_tray(self) -> None:
        self.hide()
        self._sync_live_monitor_state()
        self.minimized_to_tray.emit()

    def prepare_for_quit(self) -> None:
        self._force_close = True
        self.close()

    def _on_hero_switch_clicked(self) -> None:
        self.toggle_protection_requested.emit()

    def _on_live_strict_toggled(self, checked: bool) -> None:
        updated = self._build_config_from_ui()
        updated.strict_mode = bool(checked)
        self._settings_strict_switch.blockSignals(True)
        self._settings_strict_switch.setChecked(bool(checked))
        self._settings_strict_switch.blockSignals(False)
        self.config_saved.emit(updated.normalized())

    def _select_power_card(self, mode_key: str) -> None:
        self._selected_power_mode = mode_key
        for key, card in self._power_cards.items():
            card.set_selected(key == mode_key)
        self._interval_spin.setEnabled(mode_key == "interval")

    def _on_apply_power(self) -> None:
        updated = self._build_config_from_ui()
        updated.power_mode = self._selected_power_mode
        updated.eco_fps = self._eco_fps_spin.value()
        updated.interval_seconds = self._interval_spin.value()
        self.config_saved.emit(updated.normalized())
        self._power_feedback.setText("Mode daya diterapkan ✓")
        QTimer.singleShot(2500, lambda: self._power_feedback.setText(""))

    def _on_save_settings(self) -> None:
        updated = self._build_config_from_ui()
        self.config_saved.emit(updated)
        self._settings_feedback.setText("Pengaturan tersimpan ✓")
        QTimer.singleShot(2500, lambda: self._settings_feedback.setText(""))

    def _build_config_from_ui(self) -> AppConfig:
        return AppConfig(
            enabled=self._cfg.enabled,
            camera_index=self._cam_spin.value(),
            target_fps=self._fps_spin.value(),
            max_num_faces=self._cfg.max_num_faces,
            trigger_seconds=self._trigger_spin.value(),
            cooldown_seconds=self._cooldown_spin.value(),
            grace_miss_seconds=self._cfg.grace_miss_seconds,
            max_yaw_deg=self._yaw_spin.value(),
            max_pitch_deg=self._pitch_spin.value(),
            max_iris_offset=self._cfg.max_iris_offset,
            min_detection_confidence=self._cfg.min_detection_confidence,
            strict_mode=self._settings_strict_switch.isChecked(),
            privacy_mode=self._mode_combo.currentData(),
            blur_strength=self._blur_slider.value(),
            overlay_opacity=self._cfg.overlay_opacity,
            show_camera_indicator=self._indicator_switch.isChecked(),
            start_with_windows=self._autostart_switch.isChecked(),
            power_mode=self._selected_power_mode,
            eco_fps=self._eco_fps_spin.value(),
            interval_seconds=self._interval_spin.value(),
        ).normalized()

    def load_config(self, cfg: AppConfig) -> None:
        normalized = cfg.normalized()
        self._cfg = normalized
        self._trigger_spin.setValue(normalized.trigger_seconds)
        self._cooldown_spin.setValue(normalized.cooldown_seconds)
        self._yaw_spin.setValue(normalized.max_yaw_deg)
        self._pitch_spin.setValue(normalized.max_pitch_deg)
        self._settings_strict_switch.setChecked(normalized.strict_mode)
        self._live_strict_switch.setChecked(normalized.strict_mode)

        idx = self._mode_combo.findData(normalized.privacy_mode)
        self._mode_combo.setCurrentIndex(max(0, idx))
        self._blur_slider.setValue(normalized.blur_strength)
        self._blur_val_lbl.setText(str(normalized.blur_strength))
        self._indicator_switch.setChecked(normalized.show_camera_indicator)

        self._fps_spin.setValue(normalized.target_fps)
        self._cam_spin.setValue(normalized.camera_index)
        self._autostart_switch.setChecked(normalized.start_with_windows)

        self._eco_fps_spin.setValue(normalized.eco_fps)
        self._interval_spin.setValue(normalized.interval_seconds)
        self._select_power_card(normalized.power_mode)

    def update_status(
        self,
        state: GuardState,
        camera_status: str,
        enabled: bool,
        paused_temporarily: bool,
        face_count: int,
        blur_count: int,
    ) -> None:
        """Synchronize dashboard hero card and metrics with current guard state."""
        self._hero_switch.blockSignals(True)
        self._hero_switch.setChecked(enabled)
        self._hero_switch.blockSignals(False)

        if not enabled:
            self._hero_dot.setStyleSheet("font-size: 22px; color: #F59E0B;")
            self._hero_title.setText("Dijeda Sementara" if paused_temporarily else "Proteksi Nonaktif")
            self._hero_desc.setText("Kamera dilepas sepenuhnya agar hemat daya dan bebas dipakai aplikasi lain.")
            cam_text = "Nonaktif"
        elif camera_status == "CAMERA_BUSY":
            self._hero_dot.setStyleSheet("font-size: 22px; color: #94A3B8;")
            self._hero_title.setText("Kamera Sibuk")
            self._hero_desc.setText("Webcam sedang dipakai aplikasi lain (mis. Zoom/Meet). Mencoba ulang otomatis...")
            cam_text = "Dipakai App Lain"
        elif camera_status == "SLEEPING":
            self._hero_dot.setStyleSheet("font-size: 22px; color: #38BDF8;")
            self._hero_title.setText("Mode Hemat Daya (Tidur)")
            self._hero_desc.setText("Kamera dimatikan sementara hingga jadwal pemindaian berikutnya.")
            cam_text = "Tidur (Hemat)"
        elif state == GuardState.THREAT:
            self._hero_dot.setStyleSheet("font-size: 22px; color: #EF4444;")
            self._hero_title.setText("Pengintip Terdeteksi!")
            self._hero_desc.setText("Layar dilindungi sampai wajah kedua berhenti menatap.")
            cam_text = "Aktif (Ancaman)"
        elif state == GuardState.WARNING:
            self._hero_dot.setStyleSheet("font-size: 22px; color: #F97316;")
            self._hero_title.setText("Mengawasi Wajah Kedua...")
            self._hero_desc.setText("Mendeteksi arah tatapan wajah kedua di sekitar layar Anda.")
            cam_text = "Aktif (Waspada)"
        else:
            self._hero_dot.setStyleSheet("font-size: 22px; color: #22C55E;")
            self._hero_title.setText("Proteksi Aktif")
            self._hero_desc.setText(
                "Kamera memantau secara lokal di RAM. Layar otomatis di-blur jika pengintip menatap > 1 detik."
            )
            cam_text = "Aktif"

        self._metric_cam.setText(cam_text)
        self._metric_faces.setText(f"{face_count} wajah")
        self._metric_blurs.setText(f"{blur_count} kali")

    def update_power_telemetry(self, _fps: float, label: str) -> None:
        self._metric_power.setText(label)

    def update_preview_frame(
        self,
        frame_bgr: np.ndarray,
        analysis: FrameAnalysis,
        snapshot: DecisionSnapshot,
    ) -> None:
        """Render mirrored webcam frame with bounding boxes inside Live Monitor."""
        if self._stack.currentIndex() != 1 or not self.isVisible():
            return

        annotated = cv2.flip(frame_bgr, 1)
        h, w = annotated.shape[:2]

        for face in analysis.faces:
            x_min, y_min, x_max, y_max = face.bbox
            px1 = int((1.0 - x_max) * w)
            px2 = int((1.0 - x_min) * w)
            py1 = int(y_min * h)
            py2 = int(y_max * h)

            if face.is_primary:
                color = (94, 197, 34)  # Emerald BGR
                tag = "Pemilik"
            elif face.is_looking_at_screen:
                color = (56, 107, 217)  # Terracotta BGR
                tag = f"Menatap (Y:{face.yaw_deg:+.0f} P:{face.pitch_deg:+.0f})"
            else:
                color = (163, 148, 130)
                tag = f"Lewat (Y:{face.yaw_deg:+.0f} P:{face.pitch_deg:+.0f})"

            cv2.rectangle(annotated, (px1, py1), (px2, py2), color, 2)
            cv2.putText(
                annotated,
                tag,
                (px1, max(22, py1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                color,
                2,
                cv2.LINE_AA,
            )

        rgb = np.ascontiguousarray(cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB))
        qimg = QImage(rgb.data, w, h, w * 3, QImage.Format_RGB888).copy()
        pixmap = QPixmap.fromImage(qimg).scaled(
            self._video_label.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        self._video_label.setPixmap(pixmap)

        self._live_faces_badge.setText(f"Wajah: {snapshot.face_count}")
        self._live_status_label.setText(f"Status: {snapshot.state.value}")
        self._live_progress.setValue(int(snapshot.trigger_progress * 100))
        self._live_progress.setFormat(f"Durasi Tatapan: {snapshot.gaze_duration:.2f}s")

        if snapshot.state == GuardState.THREAT:
            self._live_progress.setStyleSheet("QProgressBar::chunk { background-color: #EF4444; }")
        elif snapshot.state == GuardState.WARNING:
            self._live_progress.setStyleSheet("QProgressBar::chunk { background-color: #D96B38; }")
        else:
            self._live_progress.setStyleSheet("QProgressBar::chunk { background-color: #22C55E; }")
