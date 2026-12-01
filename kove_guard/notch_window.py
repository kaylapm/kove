"""Top-docked MacBook-style Light Ceramic & Kove Orange Living Notch."""

from __future__ import annotations

import math
import time

import cv2
import numpy as np
from PySide6.QtCore import (
    QPoint,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygon,
    QRadialGradient,
    QRegion,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from kove_guard.config import AppConfig
from kove_guard.decision import DecisionSnapshot, GuardState
from kove_guard.detector import FrameAnalysis
from kove_guard.theme import ToggleSwitch

_ANGLE_PRESETS = {
    "strict": (22.0, 20.0),
    "normal": (32.0, 28.0),
    "wide": (45.0, 36.0),
}

_POSTURE_PITCH_PRESETS = {
    "sensitive": 7.5,
    "normal": 10.0,
    "relaxed": 14.0,
}

_POWER_DESCRIPTIONS = {
    "adaptive": "Ringan di 2 FPS saat sendiri, otomatis 10 FPS saat ada wajah kedua.",
    "performance": "Pemindaian penuh 10 FPS terus-menerus untuk tempat sangat ramai.",
    "interval": "Kamera aktif 3 dtk lalu mati total sesuai interval yang dipilih.",
}


def _notch_outline_points(
    w: float,
    h: float,
    flare: float,
    bottom_r: float,
    inset: float = 0.0,
    segments: int = 18,
) -> list[QPointF]:
    """Return tangent-continuous clockwise points for a top-docked curved notch."""
    if w <= 0.0 or h <= 0.0:
        return []
    f = min(float(flare), max(0.0, (w - 2.0 * inset - 4.0) / 3.0), max(0.0, (h - inset) * 0.48))
    left_x = f + inset
    right_x = w - f - inset
    bottom_y = h - inset
    r = max(1.0, min(float(bottom_r) - inset, (right_x - left_x) / 2.0 - 0.5, bottom_y - f - 0.5))

    pts: list[QPointF] = [QPointF(inset, 0.0), QPointF(w - inset, 0.0)]

    # Top-right concave flare: centered at (w - inset, f), from -90 deg to -180 deg.
    for i in range(1, segments + 1):
        ang = -math.pi / 2.0 - (math.pi / 2.0) * (i / segments)
        pts.append(QPointF((w - inset) + f * math.cos(ang), f + f * math.sin(ang)))

    # Bottom-right convex corner: centered at (right_x - r, bottom_y - r), from 0 to +90 deg.
    for i in range(segments + 1):
        ang = (math.pi / 2.0) * (i / segments)
        pts.append(QPointF((right_x - r) + r * math.cos(ang), (bottom_y - r) + r * math.sin(ang)))

    # Bottom-left convex corner: centered at (left_x + r, bottom_y - r), from +90 to +180 deg.
    for i in range(segments + 1):
        ang = math.pi / 2.0 + (math.pi / 2.0) * (i / segments)
        pts.append(QPointF((left_x + r) + r * math.cos(ang), (bottom_y - r) + r * math.sin(ang)))

    # Top-left concave flare: centered at (inset, f), from 0 deg back up to -90 deg.
    for i in range(segments + 1):
        ang = -(math.pi / 2.0) * (i / segments)
        pts.append(QPointF(inset + f * math.cos(ang), f + f * math.sin(ang)))

    return pts


def _build_notch_path(
    w: float,
    h: float,
    flare: float,
    bottom_r: float,
    inset: float = 0.0,
) -> QPainterPath:
    pts = _notch_outline_points(w, h, flare, bottom_r, inset=inset)
    path = QPainterPath()
    if not pts:
        return path
    path.moveTo(pts[0])
    for pt in pts[1:]:
        path.lineTo(pt)
    path.closeSubpath()
    return path


def _build_notch_region(w: int, h: int, flare: int, bottom_r: float) -> QRegion:
    """Build a crisp high-resolution top-docked curved notch QRegion mask."""
    pts = _notch_outline_points(float(w), float(h), float(flare), bottom_r, inset=0.0)
    if not pts:
        return QRegion()
    qpts: list[QPoint] = []
    for p in pts:
        qpt = QPoint(max(0, min(w, int(round(p.x())))), max(0, min(h, int(round(p.y())))))
        if not qpts or qpts[-1] != qpt:
            qpts.append(qpt)
    return QRegion(QPolygon(qpts))


class _StatusDot(QWidget):
    """Tiny 7px status dot painted without stylesheet reparsing."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(9, 9)
        self._color = QColor("#F05A1F")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def set_color(self, hex_color: str) -> None:
        color = QColor(hex_color)
        if color != self._color:
            self._color = color
            self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(self._color)
        painter.drawEllipse(QRectF(1.0, 1.0, 7.0, 7.0))


class WatchingEyesWidget(QWidget):
    """Minimalist animated eyes integrated directly into the white notch."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(40, 22)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self._state = GuardState.SAFE
        self._camera_status = "ACTIVE"
        self._threat_side: str | None = None
        self._posture_alert = False
        self._gaze_x = 0.0
        self._gaze_y = 0.0
        self._pulse_until = 0.0
        self._expanded = False
        self._morphing = False

        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)

    def _is_static_mode(self) -> bool:
        return (
            self._camera_status in ("PAUSED", "CAMERA_BUSY", "SLEEPING")
            or self._state in (GuardState.PAUSED, GuardState.DISABLED)
        )

    def _sync_timer(self) -> None:
        should_run = self.isVisible() and not self._morphing and not self._is_static_mode()
        if not should_run:
            if self._timer.isActive():
                self._timer.stop()
            return
        interval = 80 if self._expanded else 50
        if self._timer.interval() != interval:
            self._timer.setInterval(interval)
        if not self._timer.isActive():
            self._timer.start()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:
        if self._timer.isActive():
            self._timer.stop()
        super().hideEvent(event)

    def set_expanded(self, expanded: bool) -> None:
        if self._expanded != expanded:
            self._expanded = expanded
            self._sync_timer()

    def set_morphing(self, morphing: bool) -> None:
        if self._morphing != morphing:
            self._morphing = morphing
            self._sync_timer()

    def trigger_wake_pulse(self) -> None:
        self._pulse_until = time.monotonic() + 0.55
        self.update()

    def set_visual_state(
        self,
        state: GuardState,
        camera_status: str = "ACTIVE",
        threat_side: str | None = None,
        posture_alert: bool = False,
    ) -> None:
        key = (state, camera_status, threat_side, posture_alert)
        prev = (self._state, self._camera_status, self._threat_side, self._posture_alert)
        if key == prev:
            return
        self._state = state
        self._camera_status = camera_status
        self._threat_side = threat_side
        self._posture_alert = bool(posture_alert)
        self._sync_timer()
        self.update()

    def _tick(self) -> None:
        now = time.monotonic()
        if self._state in (GuardState.WARNING, GuardState.THREAT):
            if self._threat_side == "left":
                target_x = -0.82
            elif self._threat_side == "right":
                target_x = 0.82
            else:
                target_x = 0.0
            target_y = -0.15
        elif self._posture_alert:
            target_x = 0.0
            target_y = -0.80
        else:
            target_x = 0.68 * math.sin(now * 1.4)
            target_y = 0.14 * math.sin(now * 0.85)

        self._gaze_x += (target_x - self._gaze_x) * 0.18
        self._gaze_y += (target_y - self._gaze_y) * 0.18
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w, h = float(self.width()), float(self.height())
        now = time.monotonic()
        cx_left = w * 0.36
        cx_right = w * 0.64
        cy = h * 0.50

        is_off = (
            self._camera_status in ("PAUSED", "CAMERA_BUSY")
            or self._state in (GuardState.PAUSED, GuardState.DISABLED)
        )
        if is_off:
            painter.setPen(QPen(QColor("#9CA3AF"), 1.8, Qt.SolidLine, Qt.RoundCap))
            painter.setBrush(Qt.NoBrush)
            for cx in (cx_left, cx_right):
                painter.drawArc(QRectF(cx - 4.2, cy - 3.2, 8.4, 6.0), 195 * 16, 150 * 16)
            return

        if self._camera_status == "SLEEPING":
            painter.setPen(QPen(QColor("#F59E7A"), 1.9, Qt.SolidLine, Qt.RoundCap))
            painter.setBrush(Qt.NoBrush)
            for cx in (cx_left, cx_right):
                painter.drawArc(QRectF(cx - 4.4, cy - 3.2, 8.8, 6.0), 195 * 16, 150 * 16)
            return

        is_threat = self._state == GuardState.THREAT
        is_warning = self._state == GuardState.WARNING

        blink_phase = now % 4.6
        openness = 1.0
        if blink_phase < 0.14 and not is_threat:
            openness = max(0.08, abs((blink_phase - 0.07) / 0.07))

        eye_rx = 3.6
        eye_ry = (6.0 if (is_warning or is_threat or self._posture_alert) else 5.6) * openness

        if is_threat:
            top_col = QColor("#FF8547")
            bot_col = QColor("#F05A1F")
            halo_col: QColor | None = QColor(240, 90, 31, 46)
        elif is_warning or self._posture_alert or now < self._pulse_until:
            top_col = QColor("#FBBF24")
            bot_col = QColor("#F59E0B")
            halo_col = QColor(245, 158, 11, 36)
        else:
            top_col = QColor("#3F3F46")
            bot_col = QColor("#18181B")
            halo_col = None

        shift_x = self._gaze_x * 2.8
        shift_y = self._gaze_y * 1.8

        for cx in (cx_left, cx_right):
            ex = cx + shift_x
            ey = cy + shift_y

            if halo_col is not None:
                halo = QRadialGradient(QPointF(ex, ey), eye_ry * 1.85)
                halo.setColorAt(0.0, halo_col)
                halo.setColorAt(1.0, QColor(halo_col.red(), halo_col.green(), halo_col.blue(), 0))
                painter.setPen(Qt.NoPen)
                painter.setBrush(halo)
                painter.drawEllipse(QPointF(ex, ey), eye_rx * 2.1, max(1.5, eye_ry * 1.75))

            eye_rect = QRectF(ex - eye_rx, ey - eye_ry, eye_rx * 2.0, max(1.6, eye_ry * 2.0))
            fill_grad = QLinearGradient(eye_rect.topLeft(), eye_rect.bottomLeft())
            fill_grad.setColorAt(0.0, top_col)
            fill_grad.setColorAt(1.0, bot_col)
            painter.setPen(Qt.NoPen)
            painter.setBrush(fill_grad)
            painter.drawRoundedRect(eye_rect, eye_rx, eye_rx)

            if openness > 0.35:
                painter.setBrush(QColor(255, 255, 255, 195))
                painter.drawEllipse(QPointF(ex - 0.9, ey - eye_ry * 0.42), 0.9, 1.1)


class LivingNotchWindow(QWidget):
    """Minimal, snappy White & Orange Living Notch anchored top-center."""

    toggle_protection_requested = Signal()
    pause_requested = Signal(int)
    resume_requested = Signal()
    test_blur_requested = Signal()
    hide_notch_requested = Signal()
    config_saved = Signal(object)  # AppConfig
    live_monitor_active_changed = Signal(bool)
    quit_requested = Signal()

    SHADOW_MARGIN = 0
    NOTCH_FLARE = 12
    PEEK_W = 58
    PEEK_H = 5
    COMPACT_W = 112
    COMPACT_H = 30
    ALERT_W = 236
    ALERT_H = 34
    EXPANDED_W = 440
    EXPANDED_H = 396

    def __init__(self, cfg: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("livingNotchRoot")
        self.setWindowTitle("Kove Guard AI")
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_Hover, True)
        self.setMouseTracking(True)
        self.setAutoFillBackground(False)

        self._cfg = cfg.normalized()
        self._expanded = False
        self._hovered = False
        self._suppress_hover_until_leave = False
        self._last_polled_cursor_pos: QPoint | None = None
        self._compact_alert_active = False
        self._peek_bar_mode = False
        self._last_posture_alert_active = False
        self._force_close = False
        self._last_live_active = False
        self._border_state = "SAFE"
        self._visual_mode = "ACTIVE"
        self._last_status_key: tuple | None = None
        self._last_telemetry_text = ""
        self._last_gaze_threat = False
        self._loading_config = False

        self._anim_start_w = self.COMPACT_W
        self._anim_start_h = self.COMPACT_H
        self._anim_target_w = self.COMPACT_W
        self._anim_target_h = self.COMPACT_H
        self._anim_cur_w = float(self.COMPACT_W)
        self._anim_cur_h = float(self.COMPACT_H)
        self._anim_start_ts = 0.0
        self._anim_duration_s = 0.21
        self._anim_is_morph = False
        self._anim_active = False
        self._anim_easing = "out_cubic"

        self._bg_cache: QPixmap | None = None
        self._bg_cache_key: tuple | None = None

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(16)
        self._anim_timer.timeout.connect(self._on_anim_tick)

        self._autosave_timer = QTimer(self)
        self._autosave_timer.setSingleShot(True)
        self._autosave_timer.setInterval(250)
        self._autosave_timer.timeout.connect(self._emit_live_config)

        self._saved_clear_timer = QTimer(self)
        self._saved_clear_timer.setSingleShot(True)
        self._saved_clear_timer.setInterval(1400)
        self._saved_clear_timer.timeout.connect(self._clear_saved_label)

        self._hover_open_timer = QTimer(self)
        self._hover_open_timer.setSingleShot(True)
        self._hover_open_timer.setInterval(110)
        self._hover_open_timer.timeout.connect(self._on_hover_open)

        self._hover_close_timer = QTimer(self)
        self._hover_close_timer.setSingleShot(True)
        self._hover_close_timer.setInterval(380)
        self._hover_close_timer.timeout.connect(self._on_hover_close)

        self._hover_poll_timer = QTimer(self)
        self._hover_poll_timer.setInterval(100)
        self._hover_poll_timer.timeout.connect(self._poll_cursor_hover)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(self.NOTCH_FLARE, 0, self.NOTCH_FLARE, 0)
        outer.setSpacing(0)
        outer.setAlignment(Qt.AlignTop)

        self._build_header(outer)
        self._build_body(outer)

        self.load_config(self._cfg)
        self._sync_header_layout()
        self._apply_notch_size(self.COMPACT_W, self.COMPACT_H)

    @staticmethod
    def _make_hairline() -> QFrame:
        line = QFrame()
        line.setObjectName("hairline")
        line.setFrameShape(QFrame.HLine)
        return line

    @staticmethod
    def _make_segmented(items: list[tuple[str, object]], on_select) -> tuple[QFrame, QButtonGroup, dict]:
        track = QFrame()
        track.setObjectName("segTrack")
        row = QHBoxLayout(track)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(3)

        group = QButtonGroup(track)
        group.setExclusive(True)
        btn_map: dict[object, QPushButton] = {}
        for label, key in items:
            btn = QPushButton(label)
            btn.setObjectName("segBtn")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, k=key: on_select(k))
            group.addButton(btn)
            btn_map[key] = btn
            row.addWidget(btn, stretch=1)
        return track, group, btn_map

    def _build_header(self, parent_layout: QVBoxLayout) -> None:
        self._header = QWidget()
        self._header.setFixedHeight(self.COMPACT_H)
        self._header.setMouseTracking(True)
        self._header.setCursor(Qt.PointingHandCursor)

        row = QHBoxLayout(self._header)
        row.setContentsMargins(18, 4, 18, 4)
        row.setSpacing(0)
        self._header_row = row

        self._eyes = WatchingEyesWidget()
        row.addWidget(self._eyes)

        self._name_lbl = QLabel("Kove Guard")
        self._name_lbl.setObjectName("notchName")
        self._name_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._name_lbl.hide()
        row.addWidget(self._name_lbl)

        self._status_dot = _StatusDot()
        self._status_dot.hide()
        row.addWidget(self._status_dot)

        self._status_lbl = QLabel("Aktif")
        self._status_lbl.setObjectName("notchStatus")
        self._status_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._status_lbl.hide()
        row.addWidget(self._status_lbl)

        self._header_spacer = QWidget()
        self._header_spacer.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._header_spacer.hide()
        row.addWidget(self._header_spacer, stretch=1)

        self._header_controls = QWidget()
        ctrl_row = QHBoxLayout(self._header_controls)
        ctrl_row.setContentsMargins(0, 0, 0, 0)
        ctrl_row.setSpacing(6)

        self._header_switch = ToggleSwitch()
        self._header_switch.clicked.connect(self.toggle_protection_requested.emit)
        ctrl_row.addWidget(self._header_switch)

        collapse_btn = QPushButton("⌃")
        collapse_btn.setObjectName("iconBtn")
        collapse_btn.setFixedSize(26, 26)
        collapse_btn.setCursor(Qt.PointingHandCursor)
        collapse_btn.setToolTip("Lipat notch (Esc)")
        collapse_btn.clicked.connect(lambda: self.collapse(from_user_click=True))
        ctrl_row.addWidget(collapse_btn)

        quit_btn = QPushButton("⏻")
        quit_btn.setObjectName("iconDangerBtn")
        quit_btn.setFixedSize(26, 26)
        quit_btn.setCursor(Qt.PointingHandCursor)
        quit_btn.setToolTip("Keluar aplikasi")
        quit_btn.clicked.connect(self.quit_requested.emit)
        ctrl_row.addWidget(quit_btn)

        self._header_controls.hide()
        row.addWidget(self._header_controls)
        parent_layout.addWidget(self._header)

    def _build_body(self, parent_layout: QVBoxLayout) -> None:
        self._body = QWidget()
        self._body.hide()
        body = QVBoxLayout(self._body)
        body.setContentsMargins(14, 2, 14, 12)
        body.setSpacing(10)

        body.addWidget(self._make_hairline())

        tab_track, _grp, self._tab_btns = self._make_segmented(
            [("Status", 0), ("Kamera", 1), ("Setelan", 2)],
            self.select_tab,
        )
        body.addWidget(tab_track)

        self._stack = QStackedWidget()
        self._stack.addWidget(self._build_status_tab())
        self._stack.addWidget(self._build_camera_tab())
        self._stack.addWidget(self._build_settings_tab())
        self._stack.currentChanged.connect(lambda _i: self._sync_live_monitor_state())
        body.addWidget(self._stack, stretch=1)

        self.select_tab(0)
        parent_layout.addWidget(self._body, stretch=1)

    def _build_status_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(2, 4, 2, 0)
        layout.setSpacing(10)

        # Typographic status block (no nested SaaS cards)
        self._hero_headline = QLabel("Layar Terlindungi")
        self._hero_headline.setObjectName("heroHeadline")
        self._hero_subline = QLabel("0 wajah · 0 blur sesi ini")
        self._hero_subline.setObjectName("heroSubline")
        layout.addWidget(self._hero_headline)
        layout.addWidget(self._hero_subline)

        self._posture_banner = QLabel("Terlalu nunduk — tegakkan kepala")
        self._posture_banner.setStyleSheet(
            "background-color: #FFF3EE; color: #D64912; "
            "border: 1px solid #FBC8B5; border-radius: 10px; "
            "padding: 6px 10px; font-size: 11px; font-weight: 600;"
        )
        self._posture_banner.hide()
        layout.addWidget(self._posture_banner)

        # Quick action pills
        act_row = QHBoxLayout()
        act_row.setSpacing(6)

        self._resume_btn = QPushButton("Lanjutkan")
        self._resume_btn.setObjectName("pillPrimaryBtn")
        self._resume_btn.setCursor(Qt.PointingHandCursor)
        self._resume_btn.clicked.connect(self.resume_requested.emit)
        self._resume_btn.hide()
        act_row.addWidget(self._resume_btn, stretch=1)

        self._pause15_btn = QPushButton("Jeda 15m")
        self._pause15_btn.setObjectName("pillBtn")
        self._pause15_btn.setCursor(Qt.PointingHandCursor)
        self._pause15_btn.clicked.connect(lambda: self.pause_requested.emit(15))
        act_row.addWidget(self._pause15_btn, stretch=1)

        self._pause60_btn = QPushButton("Jeda 1j")
        self._pause60_btn.setObjectName("pillBtn")
        self._pause60_btn.setCursor(Qt.PointingHandCursor)
        self._pause60_btn.clicked.connect(lambda: self.pause_requested.emit(60))
        act_row.addWidget(self._pause60_btn, stretch=1)

        self._test_blur_btn = QPushButton("Tes Blur")
        self._test_blur_btn.setObjectName("pillBtn")
        self._test_blur_btn.setCursor(Qt.PointingHandCursor)
        self._test_blur_btn.clicked.connect(self.test_blur_requested.emit)
        act_row.addWidget(self._test_blur_btn, stretch=1)
        layout.addLayout(act_row)

        layout.addWidget(self._make_hairline())

        # Inline Power Mode section
        pwr_head = QHBoxLayout()
        pwr_title = QLabel("Mode Daya")
        pwr_title.setObjectName("rowTitle")
        self._power_telemetry_lbl = QLabel("Adaptif · Eco 2 FPS")
        self._power_telemetry_lbl.setObjectName("rowValue")
        pwr_head.addWidget(pwr_title)
        pwr_head.addStretch()
        pwr_head.addWidget(self._power_telemetry_lbl)
        layout.addLayout(pwr_head)

        pwr_track, _pgrp, self._power_btns = self._make_segmented(
            [("Adaptif", "adaptive"), ("Cepat", "performance"), ("Interval", "interval")],
            self._on_power_mode_selected,
        )
        layout.addWidget(pwr_track)

        self._power_desc_lbl = QLabel(_POWER_DESCRIPTIONS["adaptive"])
        self._power_desc_lbl.setObjectName("mutedCaption")
        self._power_desc_lbl.setWordWrap(True)
        layout.addWidget(self._power_desc_lbl)

        self._interval_row = QWidget()
        int_layout = QHBoxLayout(self._interval_row)
        int_layout.setContentsMargins(0, 2, 0, 0)
        int_layout.setSpacing(8)
        int_lbl = QLabel("Tidur kamera")
        int_lbl.setObjectName("mutedCaption")
        self._interval_slider = QSlider(Qt.Horizontal)
        self._interval_slider.setRange(5, 120)
        self._interval_slider.valueChanged.connect(self._on_interval_slider_changed)
        self._interval_val_lbl = QLabel("15 dtk")
        self._interval_val_lbl.setObjectName("rowValue")
        self._interval_val_lbl.setFixedWidth(44)
        self._interval_val_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        int_layout.addWidget(int_lbl)
        int_layout.addWidget(self._interval_slider, stretch=1)
        int_layout.addWidget(self._interval_val_lbl)
        self._interval_row.hide()
        layout.addWidget(self._interval_row)

        layout.addStretch()
        layout.addWidget(self._make_hairline())

        foot = QHBoxLayout()
        shortcut_lbl = QLabel("Ctrl+Alt+K · 100% Lokal")
        shortcut_lbl.setObjectName("mutedCaption")
        hide_btn = QPushButton("Sembunyikan")
        hide_btn.setObjectName("linkBtn")
        hide_btn.setCursor(Qt.PointingHandCursor)
        hide_btn.clicked.connect(self._on_hide_notch_clicked)
        foot.addWidget(shortcut_lbl)
        foot.addStretch()
        foot.addWidget(hide_btn)
        layout.addLayout(foot)
        return page

    def _build_camera_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(2, 4, 2, 0)
        layout.setSpacing(8)

        self._video_label = QLabel("Membuka kamera...\nPastikan proteksi aktif.")
        self._video_label.setAlignment(Qt.AlignCenter)
        self._video_label.setMinimumSize(368, 206)
        self._video_label.setStyleSheet(
            "background-color: #141416; color: #A1A1AA; "
            "border: 1px solid #E8E4DC; border-radius: 12px; font-size: 12px;"
        )
        layout.addWidget(self._video_label, stretch=1)

        ctrl = QHBoxLayout()
        ctrl.setSpacing(8)

        self._gaze_bar = QProgressBar()
        self._gaze_bar.setObjectName("gazeBar")
        self._gaze_bar.setProperty("threat", "false")
        self._gaze_bar.setTextVisible(False)
        self._gaze_bar.setRange(0, 100)
        self._gaze_bar.setValue(0)
        ctrl.addWidget(self._gaze_bar, stretch=1)

        self._gaze_time_lbl = QLabel("0.0s")
        self._gaze_time_lbl.setObjectName("rowValue")
        self._gaze_time_lbl.setFixedWidth(34)
        ctrl.addWidget(self._gaze_time_lbl)

        strict_lbl = QLabel("Mode Ketat")
        strict_lbl.setObjectName("rowTitle")
        ctrl.addWidget(strict_lbl)

        self._live_strict_switch = ToggleSwitch()
        self._live_strict_switch.clicked.connect(self._on_live_strict_toggled)
        ctrl.addWidget(self._live_strict_switch)

        layout.addLayout(ctrl)
        return page

    def _build_settings_tab(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(2, 2, 2, 0)
        outer.setSpacing(6)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        rows = QVBoxLayout(container)
        rows.setContentsMargins(0, 0, 6, 0)
        rows.setSpacing(0)

        def _add_row(title: str, control: QWidget, right_label: QLabel | None = None) -> None:
            row_w = QWidget()
            r_layout = QHBoxLayout(row_w)
            r_layout.setContentsMargins(2, 8, 2, 8)
            r_layout.setSpacing(8)
            lbl = QLabel(title)
            lbl.setObjectName("rowTitle")
            r_layout.addWidget(lbl)
            r_layout.addStretch()
            if right_label is not None:
                r_layout.addWidget(control)
                r_layout.addWidget(right_label)
            else:
                r_layout.addWidget(control)
            rows.addWidget(row_w)
            rows.addWidget(self._make_hairline())

        # 1. Trigger duration (0.3 .. 3.0s -> slider 3..30)
        self._trigger_slider = QSlider(Qt.Horizontal)
        self._trigger_slider.setFixedWidth(120)
        self._trigger_slider.setRange(3, 30)
        self._trigger_val = QLabel("1.0 dtk")
        self._trigger_val.setObjectName("rowValue")
        self._trigger_val.setFixedWidth(48)
        self._trigger_val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self._trigger_slider.valueChanged.connect(self._on_setting_slider_changed)
        _add_row("Durasi pemicu", self._trigger_slider, self._trigger_val)

        # 2. Cooldown (0.2 .. 2.0s -> slider 2..20)
        self._cooldown_slider = QSlider(Qt.Horizontal)
        self._cooldown_slider.setFixedWidth(120)
        self._cooldown_slider.setRange(2, 20)
        self._cooldown_val = QLabel("0.8 dtk")
        self._cooldown_val.setObjectName("rowValue")
        self._cooldown_val.setFixedWidth(48)
        self._cooldown_val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self._cooldown_slider.valueChanged.connect(self._on_setting_slider_changed)
        _add_row("Jeda buka blur", self._cooldown_slider, self._cooldown_val)

        # 3. Angle sensitivity preset
        angle_track, _agrp, self._angle_btns = self._make_segmented(
            [("Ketat", "strict"), ("Normal", "normal"), ("Lebar", "wide")],
            self._on_angle_preset_selected,
        )
        angle_track.setFixedWidth(192)
        _add_row("Sudut pandang", angle_track)

        # 4. Privacy cover mode
        mode_track, _mgrp, self._mode_btns = self._make_segmented(
            [("Blur", "blur"), ("Gelap", "dark")],
            self._on_privacy_mode_selected,
        )
        mode_track.setFixedWidth(124)
        _add_row("Tutup layar", mode_track)

        # 5. Blur strength
        self._blur_slider = QSlider(Qt.Horizontal)
        self._blur_slider.setFixedWidth(120)
        self._blur_slider.setRange(15, 75)
        self._blur_slider.setSingleStep(2)
        self._blur_val = QLabel("35")
        self._blur_val.setObjectName("rowValue")
        self._blur_val.setFixedWidth(28)
        self._blur_val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self._blur_slider.valueChanged.connect(self._on_setting_slider_changed)
        _add_row("Ketebalan blur", self._blur_slider, self._blur_val)

        # 6. Posture reminder
        self._posture_switch = ToggleSwitch()
        self._posture_switch.clicked.connect(self._emit_live_config)
        _add_row("Pengingat terlalu nunduk", self._posture_switch)

        # 7. Posture sensitivity preset
        posture_pitch_track, _ppgrp, self._posture_pitch_btns = self._make_segmented(
            [("Sensitif", "sensitive"), ("Normal", "normal"), ("Santai", "relaxed")],
            self._on_posture_pitch_selected,
        )
        posture_pitch_track.setFixedWidth(204)
        _add_row("Sensitivitas nunduk", posture_pitch_track)

        # 8. Posture reminder duration (2 .. 30s)
        self._posture_slider = QSlider(Qt.Horizontal)
        self._posture_slider.setFixedWidth(120)
        self._posture_slider.setRange(2, 30)
        self._posture_val = QLabel("3 dtk")
        self._posture_val.setObjectName("rowValue")
        self._posture_val.setFixedWidth(48)
        self._posture_val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self._posture_slider.valueChanged.connect(self._on_setting_slider_changed)
        _add_row("Durasi pengingat nunduk", self._posture_slider, self._posture_val)

        # 8. Strict mode
        self._settings_strict_switch = ToggleSwitch()
        self._settings_strict_switch.clicked.connect(self._on_settings_strict_toggled)
        _add_row("Mode ketat (semua wajah ke-2)", self._settings_strict_switch)

        # 7. Auto-hide fullscreen
        self._fullscreen_switch = ToggleSwitch()
        self._fullscreen_switch.clicked.connect(self._emit_live_config)
        _add_row("Sembunyi saat layar penuh", self._fullscreen_switch)

        # 8. Start with Windows
        self._autostart_switch = ToggleSwitch()
        self._autostart_switch.clicked.connect(self._emit_live_config)
        _add_row("Jalankan saat login", self._autostart_switch)

        # 9. Camera index
        cam_track, _cgrp, self._cam_btns = self._make_segmented(
            [("0", 0), ("1", 1), ("2", 2)],
            self._on_camera_index_selected,
        )
        cam_track.setFixedWidth(114)
        _add_row("Sumber kamera", cam_track)

        rows.addStretch()
        scroll.setWidget(container)
        outer.addWidget(scroll, stretch=1)

        foot = QHBoxLayout()
        self._saved_lbl = QLabel("")
        self._saved_lbl.setObjectName("rowValue")
        foot.addStretch()
        foot.addWidget(self._saved_lbl)
        outer.addLayout(foot)
        return page

    def is_expanded(self) -> bool:
        return self._expanded

    def _is_peek_bar_active(self) -> bool:
        return not self._expanded and not self._compact_alert_active and self._peek_bar_mode

    def _compact_target_size(self) -> tuple[int, int]:
        if self._compact_alert_active:
            return self.ALERT_W, self.ALERT_H
        if self._peek_bar_mode:
            return self.PEEK_W, self.PEEK_H
        return self.COMPACT_W, self.COMPACT_H

    def set_peek_bar(self, enabled: bool) -> None:
        """Toggle compact notch between eyes pill and minimal top-edge indicator bar."""
        enabled = bool(enabled)
        if enabled == self._peek_bar_mode:
            return
        self._peek_bar_mode = enabled
        self._bg_cache = None
        if self._expanded or self._compact_alert_active:
            return
        target_w, target_h = self._compact_target_size()
        if self.isVisible():
            self._start_size_anim(
                target_w,
                target_h,
                duration_ms=180,
                is_morph=False,
                easing="in_out_cubic",
            )
        elif not self._anim_active:
            self._apply_notch_size(target_w, target_h)
            self._sync_header_layout()
            self._header.setVisible(not self._is_peek_bar_active())
            self.update()

    def _sync_header_layout(self) -> None:
        if self._expanded:
            self._header.setFixedHeight(40)
            self._header_row.setContentsMargins(14, 8, 14, 4)
            self._header_row.setSpacing(8)
            self._name_lbl.setText("Kove Guard")
            self._name_lbl.show()
            self._status_dot.show()
            self._status_lbl.show()
            self._header_spacer.show()
            self._header_controls.show()
        elif self._compact_alert_active:
            self._header.setFixedHeight(self.ALERT_H)
            self._header_row.setContentsMargins(12, 3, 12, 5)
            self._header_row.setSpacing(7)
            self._name_lbl.hide()
            self._status_dot.show()
            self._status_lbl.show()
            self._header_spacer.show()
            self._header_controls.hide()
        else:
            self._header.setFixedHeight(self.COMPACT_H)
            self._header_row.setContentsMargins(24, 3, 24, 5)
            self._header_row.setSpacing(0)
            self._name_lbl.hide()
            self._status_dot.hide()
            self._status_lbl.hide()
            self._header_spacer.hide()
            self._header_controls.hide()

    def _apply_notch_size(self, w: int, h: int) -> None:
        total_w = w + self.SHADOW_MARGIN * 2
        total_h = h + self.SHADOW_MARGIN * 2
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            x = geo.center().x() - total_w // 2
            y = geo.top()
        else:
            x, y = 200, 0
        self.setFixedSize(total_w, total_h)
        self.move(x, y)

        if total_h <= self.PEEK_H + 2:
            r = min(3.0, max(1.0, total_h / 2.0))
            path = QPainterPath()
            path.addRoundedRect(QRectF(0.0, -r, float(total_w), float(total_h) + r), r, r)
            self.setMask(QRegion(path.toFillPolygon().toPolygon()))
        else:
            bottom_r = 14.0 if (not self._expanded and h <= self.ALERT_H + 2) else 22.0
            self.setMask(_build_notch_region(total_w, total_h, self.NOTCH_FLARE, bottom_r))

    def _start_size_anim(
        self,
        target_w: int,
        target_h: int,
        duration_ms: int = 210,
        is_morph: bool = False,
        easing: str = "out_cubic",
    ) -> None:
        start_w = self._anim_cur_w if self._anim_active else float(max(self.PEEK_W, self.width()))
        start_h = self._anim_cur_h if self._anim_active else float(max(self.PEEK_H, self.height()))
        self._anim_start_w = int(round(start_w))
        self._anim_start_h = int(round(start_h))
        self._anim_cur_w = start_w
        self._anim_cur_h = start_h
        self._anim_target_w = target_w
        self._anim_target_h = target_h
        self._anim_start_ts = time.monotonic()
        self._anim_duration_s = max(0.01, duration_ms / 1000.0)
        self._anim_is_morph = is_morph
        self._anim_easing = easing
        self._anim_active = True

        # Size OS window ONCE to the bounding canvas for this transition (zero per-frame SetWindowPos/SetWindowRgn).
        canvas_w = int(max(start_w, target_w))
        canvas_h = int(max(start_h, target_h))
        self._body.hide()
        self._header.hide()
        self.clearMask()

        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            x = geo.center().x() - canvas_w // 2
            y = geo.top()
        else:
            x, y = 200, 0
        self.setFixedSize(canvas_w, canvas_h)
        self.move(x, y)

        self._anim_timer.start()
        self.update()

    def _on_anim_tick(self) -> None:
        t = min(1.0, (time.monotonic() - self._anim_start_ts) / self._anim_duration_s)
        if self._anim_easing == "in_out_cubic":
            eased = 4.0 * (t ** 3) if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0
        else:
            eased = 1.0 - (1.0 - t) ** 3
        self._anim_cur_w = self._anim_start_w + (self._anim_target_w - self._anim_start_w) * eased
        self._anim_cur_h = self._anim_start_h + (self._anim_target_h - self._anim_start_h) * eased
        self.update()
        if t >= 1.0:
            self._anim_timer.stop()
            self._anim_active = False
            self._on_anim_finished()

    def _on_anim_finished(self) -> None:
        self._anim_is_morph = False
        self._anim_active = False
        self._eyes.set_morphing(False)
        self._sync_header_layout()
        if self._expanded:
            self._apply_notch_size(self.EXPANDED_W, self.EXPANDED_H)
            self._header.show()
            self._body.show()
        else:
            self._body.hide()
            target_w, target_h = self._compact_target_size()
            self._apply_notch_size(target_w, target_h)
            if self._is_peek_bar_active():
                self._header.hide()
            else:
                self._header.show()
        self._sync_live_monitor_state()
        self.update()

    def expand(self, tab_index: int | None = None, activate: bool = True) -> None:
        """Smoothly expand the Living Notch downward from top-center."""
        self._hover_open_timer.stop()
        self._hover_close_timer.stop()
        if tab_index is not None:
            self.select_tab(tab_index)
        if not self.isVisible():
            self.show()

        if not self._expanded:
            self._expanded = True
            self._eyes.set_expanded(True)
            self._eyes.set_morphing(True)
            self._sync_header_layout()
            self._start_size_anim(
                self.EXPANDED_W,
                self.EXPANDED_H,
                duration_ms=210,
                is_morph=True,
                easing="out_cubic",
            )
        self.raise_()
        if activate:
            self.activateWindow()

    def collapse(self, from_user_click: bool = False) -> None:
        """Smoothly collapse back into the compact watching-eyes notch pill."""
        self._hover_open_timer.stop()
        self._hover_close_timer.stop()
        if from_user_click:
            self._suppress_hover_until_leave = True
        if not self._expanded:
            return
        self._expanded = False
        self._body.hide()
        self._eyes.set_expanded(False)
        self._eyes.set_morphing(True)
        self._sync_header_layout()
        self._sync_live_monitor_state()
        target_w, target_h = self._compact_target_size()
        self._start_size_anim(
            target_w,
            target_h,
            duration_ms=240,
            is_morph=True,
            easing="in_out_cubic",
        )

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._force_close and not self._hover_poll_timer.isActive():
            self._hover_poll_timer.start()

    def hideEvent(self, event) -> None:
        self._hover_poll_timer.stop()
        super().hideEvent(event)

    def select_tab(self, index: int) -> None:
        clamped = max(0, min(self._stack.count() - 1, int(index)))
        self._stack.setCurrentIndex(clamped)
        for idx, btn in self._tab_btns.items():
            btn.setChecked(idx == clamped)
        self._sync_live_monitor_state()

    def _sync_live_monitor_state(self) -> None:
        active = (
            self.isVisible()
            and self._expanded
            and self._body.isVisible()
            and self._stack.currentIndex() == 1
        )
        if active != self._last_live_active:
            self._last_live_active = active
            self.live_monitor_active_changed.emit(active)

    def _poll_cursor_hover(self) -> None:
        if self._force_close or not self.isVisible() or self._anim_active:
            return
        pos = QCursor.pos()
        moved = self._last_polled_cursor_pos is not None and pos != self._last_polled_cursor_pos
        self._last_polled_cursor_pos = pos
        hitbox = (
            self.geometry().adjusted(-10, 0, 10, 10)
            if self._is_peek_bar_active()
            else self.geometry().adjusted(-2, 0, 2, 4)
        )
        inside = hitbox.contains(pos)
        if inside:
            self._hovered = True
            self._hover_close_timer.stop()
            if (
                not self._expanded
                and not self._suppress_hover_until_leave
                and not self._hover_open_timer.isActive()
            ):
                self._hover_open_timer.start()
        else:
            self._suppress_hover_until_leave = False
            if self._expanded and moved:
                self._hovered = False
                self._hover_open_timer.stop()
                if not self._hover_close_timer.isActive():
                    self._hover_close_timer.start()

    def _on_hover_open(self) -> None:
        if (
            not self._expanded
            and not self._force_close
            and not self._suppress_hover_until_leave
            and self._hovered
        ):
            self.expand(activate=False)

    def _on_hover_close(self) -> None:
        if not self._expanded or self._force_close:
            return
        if QApplication.activePopupWidget() is not None or QApplication.mouseButtons() != Qt.NoButton:
            self._hover_close_timer.start()
            return
        if self._hovered or self.geometry().contains(QCursor.pos()):
            return
        self.collapse()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self._hover_close_timer.stop()
        if not self._expanded and not self._suppress_hover_until_leave:
            self._hover_open_timer.start()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._suppress_hover_until_leave = False
        self._hover_open_timer.stop()
        if self._expanded:
            self._hover_close_timer.start()
        super().leaveEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape and self._expanded:
            self.collapse()
            return
        super().keyPressEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and not self._expanded:
            self.expand(0)
            return
        super().mousePressEvent(event)

    def closeEvent(self, event) -> None:
        if self._force_close:
            self._last_live_active = False
            self.live_monitor_active_changed.emit(False)
            super().closeEvent(event)
            return
        event.ignore()
        self.collapse()

    def prepare_for_quit(self) -> None:
        self._force_close = True
        self._anim_active = False
        self._autosave_timer.stop()
        self._saved_clear_timer.stop()
        self._hover_poll_timer.stop()
        self._hover_open_timer.stop()
        self._hover_close_timer.stop()
        self._anim_timer.stop()
        self._bg_cache = None
        self._bg_cache_key = None
        self._eyes.set_morphing(True)
        self.close()

    def _clear_saved_label(self) -> None:
        self._saved_lbl.setText("")

    def _render_notch_background(self, w: int, h: int, is_compact: bool) -> QPixmap:
        """Render settled notch backdrop, Kove aurora glow, and border once into a cache pixmap."""
        pm = QPixmap(max(1, w), max(1, h))
        pm.fill(Qt.transparent)
        painter = QPainter(pm)
        painter.setRenderHint(QPainter.Antialiasing)

        wf, hf = float(w), float(h)
        if h <= self.PEEK_H + 2:
            r = min(2.5, hf / 2.0)
            bar_path = QPainterPath()
            bar_path.addRoundedRect(QRectF(0.0, -r, wf, hf + r), r, r)
            painter.save()
            painter.setClipPath(bar_path)

            bar_grad = QLinearGradient(0.0, 0.0, wf, 0.0)
            if self._visual_mode == "THREAT":
                c0, c1 = QColor("#FB7185"), QColor("#E11D48")
            elif self._visual_mode == "WARNING":
                c0, c1 = QColor("#FBBF24"), QColor("#F05A1F")
            elif self._visual_mode == "SLEEPING":
                c0, c1 = QColor("#F7B496"), QColor("#F59E7A")
            elif self._visual_mode == "PAUSED":
                c0, c1 = QColor(156, 163, 175, 200), QColor(138, 144, 156, 215)
            else:
                c0, c1 = QColor("#FF8547"), QColor("#F05A1F")
            bar_grad.setColorAt(0.0, c0)
            bar_grad.setColorAt(0.5, c1)
            bar_grad.setColorAt(1.0, c0)
            painter.fillRect(0, 0, w, h, bar_grad)
            painter.fillRect(QRectF(0.0, 0.0, wf, 1.0), QColor(255, 255, 255, 70))
            painter.restore()
            painter.end()
            return pm

        bottom_r = 14.0 if is_compact else 22.0
        flare = float(self.NOTCH_FLARE)

        clip_path = _build_notch_path(wf, hf, flare, bottom_r, inset=0.0)
        painter.save()
        painter.setClipPath(clip_path)

        base_grad = QLinearGradient(0.0, 0.0, 0.0, hf)
        base_grad.setColorAt(0.0, QColor("#FFFFFF"))
        base_grad.setColorAt(0.72, QColor("#FCFBF9"))
        base_grad.setColorAt(1.0, QColor("#F8F4EE"))
        painter.fillRect(0, 0, w, h, base_grad)

        if self._visual_mode == "THREAT":
            left_c, mid_c, right_c = QColor("#FB7185"), QColor("#E11D48"), QColor("#F43F5E")
            alpha = 110 if is_compact else 42
        elif self._visual_mode == "WARNING":
            left_c, mid_c, right_c = QColor("#FFA96B"), QColor("#F05A1F"), QColor("#FF6B30")
            alpha = 95 if is_compact else 36
        elif self._visual_mode == "SLEEPING":
            left_c, mid_c, right_c = QColor("#F8BA9E"), QColor("#F59E7A"), QColor("#F7B090")
            alpha = 42 if is_compact else 18
        elif self._visual_mode == "PAUSED":
            left_c, mid_c, right_c = QColor("#DDD9D2"), QColor("#D6D3CD"), QColor("#DDD9D2")
            alpha = 36 if is_compact else 14
        else:
            left_c, mid_c, right_c = QColor("#FF9F5A"), QColor("#F05A1F"), QColor("#FF6B3D")
            alpha = 62 if is_compact else 26

        glow_r = max(24.0, hf * 0.90) if is_compact else min(wf * 0.34, 150.0)
        glow_spots = (
            (flare + (wf - 2.0 * flare) * 0.22, left_c, int(alpha * 0.85)),
            (wf * 0.50, mid_c, alpha),
            (flare + (wf - 2.0 * flare) * 0.78, right_c, int(alpha * 0.85)),
        )
        painter.setPen(Qt.NoPen)
        for gx, gcol, ga in glow_spots:
            rg = QRadialGradient(QPointF(gx, hf), glow_r)
            c_start = QColor(gcol)
            c_start.setAlpha(ga)
            c_end = QColor(gcol)
            c_end.setAlpha(0)
            rg.setColorAt(0.0, c_start)
            rg.setColorAt(1.0, c_end)
            painter.setBrush(rg)
            painter.drawEllipse(QPointF(gx, hf), glow_r * 1.35, glow_r * 0.95)

        painter.restore()

        border_pts = _notch_outline_points(wf, hf, flare, bottom_r, inset=0.75)
        if len(border_pts) >= 2:
            stroke_path = QPainterPath()
            stroke_path.moveTo(border_pts[1])
            for pt in border_pts[2:]:
                stroke_path.lineTo(pt)
            if self._border_state == "THREAT":
                border_color = QColor("#E11D48")
                border_w = 1.4
            elif self._border_state == "WARNING":
                border_color = QColor("#F05A1F")
                border_w = 1.3
            else:
                border_color = QColor("#E6E1D9")
                border_w = 1.25
            painter.setPen(QPen(border_color, border_w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(stroke_path)

        painter.end()
        return pm

    def _get_bg_pixmap(self) -> QPixmap:
        w, h = self.width(), self.height()
        is_compact = not self._expanded and h <= self.ALERT_H + 2
        key = (w, h, self._visual_mode, self._border_state, is_compact)
        if self._bg_cache is None or self._bg_cache_key != key:
            self._bg_cache = self._render_notch_background(w, h, is_compact)
            self._bg_cache_key = key
        return self._bg_cache

    def _paint_morph_frame(self, painter: QPainter) -> None:
        cur_w = max(float(self.PEEK_W), self._anim_cur_w)
        cur_h = max(float(self.PEEK_H), self._anim_cur_h)
        dx = (self.width() - cur_w) / 2.0
        if cur_h <= 12.0:
            r = min(3.0, cur_h / 2.0)
            bar_path = QPainterPath()
            bar_path.addRoundedRect(QRectF(dx, -r, cur_w, cur_h + r), r, r)
            bar_grad = QLinearGradient(dx, 0.0, dx + cur_w, 0.0)
            if self._visual_mode == "THREAT":
                c0, c1 = QColor("#FB7185"), QColor("#E11D48")
            elif self._visual_mode == "WARNING":
                c0, c1 = QColor("#FBBF24"), QColor("#F05A1F")
            elif self._visual_mode == "SLEEPING":
                c0, c1 = QColor("#F7B496"), QColor("#F59E7A")
            elif self._visual_mode == "PAUSED":
                c0, c1 = QColor(156, 163, 175, 200), QColor(138, 144, 156, 215)
            else:
                c0, c1 = QColor("#FF8547"), QColor("#F05A1F")
            bar_grad.setColorAt(0.0, c0)
            bar_grad.setColorAt(0.5, c1)
            bar_grad.setColorAt(1.0, c0)
            painter.setPen(Qt.NoPen)
            painter.setBrush(bar_grad)
            painter.drawPath(bar_path)
            return

        is_compact = cur_h <= self.ALERT_H + 2.0
        bottom_r = 14.0 if is_compact else 22.0
        flare = float(self.NOTCH_FLARE)

        pts = _notch_outline_points(cur_w, cur_h, flare, bottom_r, inset=0.75, segments=10)
        if len(pts) < 3:
            return
        fill_path = QPainterPath()
        fill_path.moveTo(pts[0].x() + dx, pts[0].y())
        for pt in pts[1:]:
            fill_path.lineTo(pt.x() + dx, pt.y())
        fill_path.closeSubpath()

        base_grad = QLinearGradient(0.0, 0.0, 0.0, cur_h)
        base_grad.setColorAt(0.0, QColor("#FFFFFF"))
        base_grad.setColorAt(1.0, QColor("#F8F4EE"))
        painter.setPen(Qt.NoPen)
        painter.setBrush(base_grad)
        painter.drawPath(fill_path)

        # Single fast linear bottom-edge tint while animating
        painter.save()
        painter.setClipPath(fill_path)
        tint_h = min(cur_h * 0.55, 42.0)
        tint_col = (
            QColor(225, 29, 72, 34)
            if self._visual_mode == "THREAT"
            else (
                QColor(240, 90, 31, 30)
                if self._visual_mode == "WARNING"
                else (
                    QColor(214, 211, 205, 24)
                    if self._visual_mode == "PAUSED"
                    else QColor(240, 90, 31, 22)
                )
            )
        )
        tint_grad = QLinearGradient(0.0, cur_h - tint_h, 0.0, cur_h)
        tint_grad.setColorAt(0.0, QColor(tint_col.red(), tint_col.green(), tint_col.blue(), 0))
        tint_grad.setColorAt(1.0, tint_col)
        painter.fillRect(QRectF(dx, cur_h - tint_h, cur_w, tint_h), tint_grad)
        painter.restore()

        stroke_path = QPainterPath()
        stroke_path.moveTo(pts[1].x() + dx, pts[1].y())
        for pt in pts[2:]:
            stroke_path.lineTo(pt.x() + dx, pt.y())
        border_color = (
            QColor("#E11D48")
            if self._border_state == "THREAT"
            else (QColor("#F05A1F") if self._border_state == "WARNING" else QColor("#E6E1D9"))
        )
        painter.setPen(QPen(border_color, 1.25, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(stroke_path)

        # Minimalist eyes centered smoothly during the morph
        if cur_h >= 20.0:
            mid_x = self.width() / 2.0
            eye_y = 15.0
            if self._visual_mode in ("PAUSED", "SLEEPING"):
                pen_col = QColor("#F59E7A") if self._visual_mode == "SLEEPING" else QColor("#9CA3AF")
                painter.setPen(QPen(pen_col, 1.8, Qt.SolidLine, Qt.RoundCap))
                for ox in (-6.0, 6.0):
                    painter.drawArc(QRectF(mid_x + ox - 4.0, eye_y - 3.0, 8.0, 5.6), 195 * 16, 150 * 16)
            else:
                eye_col = (
                    QColor("#F05A1F")
                    if self._visual_mode == "THREAT"
                    else (QColor("#F59E0B") if self._visual_mode == "WARNING" else QColor("#27272A"))
                )
                painter.setPen(Qt.NoPen)
                painter.setBrush(eye_col)
                for ox in (-5.6, 5.6):
                    painter.drawRoundedRect(QRectF(mid_x + ox - 3.2, eye_y - 5.2, 6.4, 10.4), 3.2, 3.2)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        painter.setCompositionMode(QPainter.CompositionMode_Source)
        painter.fillRect(self.rect(), Qt.transparent)
        painter.setCompositionMode(QPainter.CompositionMode_SourceOver)

        if self._anim_active:
            self._paint_morph_frame(painter)
            return

        painter.drawPixmap(0, 0, self._get_bg_pixmap())

    def _on_hide_notch_clicked(self) -> None:
        self.collapse()
        self.hide_notch_requested.emit()

    def _on_power_mode_selected(self, mode_key: str) -> None:
        if self._loading_config:
            return
        self._cfg.power_mode = mode_key
        for k, btn in self._power_btns.items():
            btn.setChecked(k == mode_key)
        self._power_desc_lbl.setText(_POWER_DESCRIPTIONS.get(mode_key, ""))
        self._interval_row.setVisible(mode_key == "interval")
        self._emit_live_config()

    def _on_interval_slider_changed(self, value: int) -> None:
        self._interval_val_lbl.setText(f"{value} dtk")
        if not self._loading_config:
            self._cfg.interval_seconds = value
            self._autosave_timer.start()

    def _on_live_strict_toggled(self, checked: bool) -> None:
        self._settings_strict_switch.blockSignals(True)
        self._settings_strict_switch.setChecked(checked)
        self._settings_strict_switch.blockSignals(False)
        self._cfg.strict_mode = bool(checked)
        self._emit_live_config()

    def _on_settings_strict_toggled(self, checked: bool) -> None:
        self._live_strict_switch.blockSignals(True)
        self._live_strict_switch.setChecked(checked)
        self._live_strict_switch.blockSignals(False)
        self._cfg.strict_mode = bool(checked)
        self._emit_live_config()

    def _on_angle_preset_selected(self, preset_key: str) -> None:
        if self._loading_config:
            return
        yaw, pitch = _ANGLE_PRESETS[preset_key]
        self._cfg.max_yaw_deg = yaw
        self._cfg.max_pitch_deg = pitch
        for k, btn in self._angle_btns.items():
            btn.setChecked(k == preset_key)
        self._emit_live_config()

    def _on_posture_pitch_selected(self, preset_key: str) -> None:
        if self._loading_config:
            return
        self._cfg.posture_max_pitch_deg = _POSTURE_PITCH_PRESETS[preset_key]
        for k, btn in self._posture_pitch_btns.items():
            btn.setChecked(k == preset_key)
        self._emit_live_config()

    def _on_privacy_mode_selected(self, mode_key: str) -> None:
        if self._loading_config:
            return
        self._cfg.privacy_mode = mode_key
        for k, btn in self._mode_btns.items():
            btn.setChecked(k == mode_key)
        self._emit_live_config()

    def _on_camera_index_selected(self, index: int) -> None:
        if self._loading_config:
            return
        self._cfg.camera_index = int(index)
        for k, btn in self._cam_btns.items():
            btn.setChecked(k == index)
        self._emit_live_config()

    def _on_setting_slider_changed(self) -> None:
        trig = self._trigger_slider.value() / 10.0
        cool = self._cooldown_slider.value() / 10.0
        blur = self._blur_slider.value()
        if blur % 2 == 0:
            blur += 1
        self._trigger_val.setText(f"{trig:.1f} dtk")
        self._cooldown_val.setText(f"{cool:.1f} dtk")
        self._blur_val.setText(str(blur))
        self._posture_val.setText(f"{self._posture_slider.value()} dtk")
        if not self._loading_config:
            self._cfg.trigger_seconds = trig
            self._cfg.cooldown_seconds = cool
            self._cfg.blur_strength = blur
            self._cfg.posture_trigger_seconds = float(self._posture_slider.value())
            self._autosave_timer.start()

    def _emit_live_config(self) -> None:
        if self._loading_config:
            return
        updated = AppConfig(
            enabled=self._cfg.enabled,
            camera_index=self._cfg.camera_index,
            target_fps=self._cfg.target_fps,
            max_num_faces=self._cfg.max_num_faces,
            trigger_seconds=self._trigger_slider.value() / 10.0,
            cooldown_seconds=self._cooldown_slider.value() / 10.0,
            grace_miss_seconds=self._cfg.grace_miss_seconds,
            max_yaw_deg=self._cfg.max_yaw_deg,
            max_pitch_deg=self._cfg.max_pitch_deg,
            max_iris_offset=self._cfg.max_iris_offset,
            min_detection_confidence=self._cfg.min_detection_confidence,
            strict_mode=self._settings_strict_switch.isChecked(),
            privacy_mode=self._cfg.privacy_mode,
            blur_strength=self._blur_slider.value(),
            overlay_opacity=self._cfg.overlay_opacity,
            show_camera_indicator=self._cfg.show_camera_indicator,
            auto_hide_fullscreen=self._fullscreen_switch.isChecked(),
            start_with_windows=self._autostart_switch.isChecked(),
            power_mode=self._cfg.power_mode,
            eco_fps=self._cfg.eco_fps,
            interval_seconds=self._interval_slider.value(),
            posture_reminder_enabled=self._posture_switch.isChecked(),
            posture_max_pitch_deg=self._cfg.posture_max_pitch_deg,
            posture_trigger_seconds=float(self._posture_slider.value()),
            posture_notify_cooldown_seconds=self._cfg.posture_notify_cooldown_seconds,
            config_version=self._cfg.config_version,
        ).normalized()
        self._cfg = updated
        self.config_saved.emit(updated)
        self._saved_lbl.setText("Tersimpan")
        self._saved_clear_timer.start()

    @staticmethod
    def _closest_angle_preset(yaw: float) -> str:
        if yaw <= 26.0:
            return "strict"
        if yaw >= 40.0:
            return "wide"
        return "normal"

    @staticmethod
    def _closest_posture_preset(pitch: float) -> str:
        if pitch <= 8.75:
            return "sensitive"
        if pitch >= 12.0:
            return "relaxed"
        return "normal"

    def load_config(self, cfg: AppConfig) -> None:
        normalized = cfg.normalized()
        self._loading_config = True
        try:
            self._cfg = normalized
            self._trigger_slider.setValue(max(3, min(30, int(round(normalized.trigger_seconds * 10)))))
            self._cooldown_slider.setValue(max(2, min(20, int(round(normalized.cooldown_seconds * 10)))))
            self._blur_slider.setValue(normalized.blur_strength)
            self._posture_slider.setValue(
                max(2, min(30, int(round(normalized.posture_trigger_seconds))))
            )
            self._on_setting_slider_changed()

            angle_key = self._closest_angle_preset(normalized.max_yaw_deg)
            for k, btn in self._angle_btns.items():
                btn.setChecked(k == angle_key)

            posture_key = self._closest_posture_preset(normalized.posture_max_pitch_deg)
            for k, btn in self._posture_pitch_btns.items():
                btn.setChecked(k == posture_key)

            for k, btn in self._mode_btns.items():
                btn.setChecked(k == normalized.privacy_mode)

            cam_idx = min(2, normalized.camera_index)
            for k, btn in self._cam_btns.items():
                btn.setChecked(k == cam_idx)

            self._posture_switch.setChecked(normalized.posture_reminder_enabled)
            self._settings_strict_switch.setChecked(normalized.strict_mode)
            self._live_strict_switch.setChecked(normalized.strict_mode)
            self._fullscreen_switch.setChecked(normalized.auto_hide_fullscreen)
            self._autostart_switch.setChecked(normalized.start_with_windows)

            for k, btn in self._power_btns.items():
                btn.setChecked(k == normalized.power_mode)
            self._power_desc_lbl.setText(_POWER_DESCRIPTIONS.get(normalized.power_mode, ""))
            self._interval_slider.setValue(normalized.interval_seconds)
            self._interval_val_lbl.setText(f"{normalized.interval_seconds} dtk")
            self._interval_row.setVisible(normalized.power_mode == "interval")
        finally:
            self._loading_config = False

    def trigger_wake_pulse(self) -> None:
        self._eyes.trigger_wake_pulse()

    def update_status(
        self,
        state: GuardState,
        camera_status: str,
        enabled: bool,
        paused_temporarily: bool,
        face_count: int,
        blur_count: int,
        threat_side: str | None = None,
        posture_alert: bool = False,
    ) -> None:
        """Diffed status update: avoids unnecessary Qt repaints on steady frames."""
        status_key = (
            state,
            camera_status,
            enabled,
            paused_temporarily,
            face_count,
            blur_count,
            threat_side,
            posture_alert,
        )
        if status_key == self._last_status_key:
            return
        self._last_status_key = status_key

        self._header_switch.blockSignals(True)
        self._header_switch.setChecked(enabled)
        self._header_switch.blockSignals(False)

        self._eyes.set_visual_state(
            state,
            camera_status,
            threat_side,
            posture_alert=enabled and posture_alert,
        )

        self._resume_btn.setVisible(not enabled)
        self._pause15_btn.setVisible(enabled)
        self._pause60_btn.setVisible(enabled)
        self._posture_banner.setVisible(enabled and posture_alert)
        self._last_posture_alert_active = bool(enabled and posture_alert)

        prev_border = self._border_state
        prev_visual = self._visual_mode
        if not enabled:
            self._border_state = "SAFE"
            self._visual_mode = "PAUSED"
            self._status_dot.set_color("#9CA3AF")
            self._status_lbl.setText("Dijeda" if paused_temporarily else "Off")
            self._hero_headline.setText("Proteksi Dijeda" if paused_temporarily else "Proteksi Nonaktif")
            self._hero_subline.setText("Kamera dilepas sepenuhnya · hemat baterai")
        elif camera_status == "CAMERA_BUSY":
            self._border_state = "SAFE"
            self._visual_mode = "PAUSED"
            self._status_dot.set_color("#9CA3AF")
            self._status_lbl.setText("Sibuk")
            self._hero_headline.setText("Kamera Dipakai App Lain")
            self._hero_subline.setText("Menunggu Zoom / Meet selesai...")
        elif camera_status == "SLEEPING":
            self._border_state = "SAFE"
            self._visual_mode = "SLEEPING"
            self._status_dot.set_color("#F59E7A")
            self._status_lbl.setText("Tidur")
            self._hero_headline.setText("Kamera Tidur (Interval)")
            self._hero_subline.setText(f"Menunggu jadwal scan · {blur_count} blur sesi ini")
        elif state == GuardState.THREAT:
            self._border_state = "THREAT"
            self._visual_mode = "THREAT"
            self._status_dot.set_color("#E11D48")
            self._status_lbl.setText("Pengintip!")
            self._hero_headline.setText("Pengintip Terdeteksi")
            self._hero_subline.setText(f"{face_count} wajah · {blur_count} blur sesi ini")
        elif state == GuardState.WARNING:
            self._border_state = "WARNING"
            self._visual_mode = "WARNING"
            self._status_dot.set_color("#F05A1F")
            self._status_lbl.setText("Waspada")
            self._hero_headline.setText("Mengawasi Wajah Kedua")
            self._hero_subline.setText(f"{face_count} wajah · {blur_count} blur sesi ini")
        elif posture_alert:
            self._border_state = "WARNING"
            self._visual_mode = "WARNING"
            self._status_dot.set_color("#F05A1F")
            self._status_lbl.setText("Tegakkan kepala")
            self._hero_headline.setText("Tegakkan Kepala")
            self._hero_subline.setText(f"{face_count} wajah · posisi terlalu menunduk")
        else:
            self._border_state = "SAFE"
            self._visual_mode = "ACTIVE"
            self._status_dot.set_color("#F05A1F")
            self._status_lbl.setText("Aktif")
            self._hero_headline.setText("Layar Terlindungi")
            self._hero_subline.setText(f"{face_count} wajah · {blur_count} blur sesi ini")

        self._compact_alert_active = bool(
            enabled
            and camera_status not in ("CAMERA_BUSY", "SLEEPING")
            and (state in (GuardState.THREAT, GuardState.WARNING) or posture_alert)
        )
        if not self._anim_active:
            self._sync_header_layout()
        if not self._expanded and not self._anim_is_morph:
            target_w, target_h = self._compact_target_size()
            need_anim = (
                (target_w != self._anim_target_w or target_h != self._anim_target_h)
                if self._anim_active
                else (target_w != self.width() or target_h != self.height())
            )
            if need_anim:
                self._start_size_anim(
                    target_w,
                    target_h,
                    duration_ms=180,
                    is_morph=False,
                    easing="in_out_cubic",
                )

        if self._border_state != prev_border or self._visual_mode != prev_visual:
            self._bg_cache = None
            self.update()

    def update_power_telemetry(self, _fps: float, label: str) -> None:
        if label != self._last_telemetry_text:
            self._last_telemetry_text = label
            self._power_telemetry_lbl.setText(label)

    def update_preview_frame(
        self,
        frame_bgr: np.ndarray,
        analysis: FrameAnalysis,
        snapshot: DecisionSnapshot,
    ) -> None:
        """Render mirrored webcam frame with clean bounding boxes in Kamera tab."""
        if not self._expanded or self._stack.currentIndex() != 1 or not self.isVisible():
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
                if self._last_posture_alert_active:
                    color = (31, 90, 240)
                    tag = f"NUNDUK P:{face.pitch_deg:+.0f}d Y:{face.center_y:.2f}"
                else:
                    color = (34, 197, 94)
                    tag = f"Pemilik P:{face.pitch_deg:+.0f}d Y:{face.center_y:.2f}"
            elif face.is_looking_at_screen:
                color = (31, 90, 240)  # #F05A1F in BGR
                tag = f"Menatap {face.yaw_deg:+.0f}d"
            else:
                color = (147, 138, 138)
                tag = f"Lewat {face.yaw_deg:+.0f}d"

            cv2.rectangle(annotated, (px1, py1), (px2, py2), color, 2)
            cv2.putText(
                annotated,
                tag,
                (px1, max(20, py1 - 7)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.50,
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

        self._gaze_bar.setValue(int(snapshot.trigger_progress * 100))
        self._gaze_time_lbl.setText(f"{snapshot.gaze_duration:.1f}s")
        is_threat = snapshot.state == GuardState.THREAT
        if is_threat != self._last_gaze_threat:
            self._last_gaze_threat = is_threat
            self._gaze_bar.setProperty("threat", "true" if is_threat else "false")
            self._gaze_bar.style().unpolish(self._gaze_bar)
            self._gaze_bar.style().polish(self._gaze_bar)
