"""Multi-monitor privacy blur and dark shield overlays."""

from __future__ import annotations

import time

import cv2
import numpy as np
from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
    QScreen,
)
from PySide6.QtWidgets import QWidget

from kove_guard.config import AppConfig


def _qpixmap_to_bgr(pixmap: QPixmap) -> np.ndarray | None:
    """Convert a QPixmap into an in-memory BGR numpy array without disk I/O."""
    qimg = pixmap.toImage().convertToFormat(QImage.Format_RGBA8888)
    width = qimg.width()
    height = qimg.height()
    if width <= 0 or height <= 0:
        return None
    buf = qimg.constBits()
    arr = np.frombuffer(buf, dtype=np.uint8).reshape((height, qimg.bytesPerLine() // 4, 4))
    rgba = arr[:, :width, :]
    return cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGR)


def _bgr_to_qpixmap(bgr: np.ndarray) -> QPixmap:
    """Convert an in-memory BGR numpy array back to a QPixmap."""
    rgb = np.ascontiguousarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    height, width = rgb.shape[:2]
    qimg = QImage(rgb.data, width, height, width * 3, QImage.Format_RGB888).copy()
    return QPixmap.fromImage(qimg)


def _threat_subtitle(threat_side: str | None) -> str:
    if threat_side == "left":
        direction = "dari arah kiri"
    elif threat_side == "right":
        direction = "dari arah kanan"
    else:
        direction = "di belakang layar"
    return f"Pengintip terdeteksi {direction}. Layar otomatis kembali saat aman."


class ScreenBlurOverlay(QWidget):
    """Frameless, non-activating always-on-top privacy cover for a single monitor."""

    def __init__(self, screen: QScreen, cfg: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self._screen = screen
        self._cfg = cfg.normalized()
        self._blurred_pixmap: QPixmap | None = None
        self._composed_pixmap: QPixmap | None = None
        self._composed_key: tuple | None = None
        self._threat_side: str | None = None
        self._fade_start_opacity = 0.0
        self._fade_target_opacity = 1.0
        self._fade_start_ts = 0.0
        self._fade_duration_s = 0.25
        self._hiding_after_fade = False
        self._fade_timer = QTimer(self)
        self._fade_timer.setInterval(16)
        self._fade_timer.timeout.connect(self._on_fade_tick)

        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.setGeometry(self._screen.geometry())

    def apply_config(self, cfg: AppConfig) -> None:
        self._cfg = cfg.normalized()
        self._composed_pixmap = None
        self._composed_key = None
        if self.isVisible():
            self.update()

    def _capture_blurred_background(self) -> QPixmap | None:
        try:
            raw = self._screen.grabWindow(0)
            if raw.isNull():
                return None
            bgr = _qpixmap_to_bgr(raw)
            if bgr is None:
                return None
            h, w = bgr.shape[:2]
            small_w = max(64, w // 8)
            small_h = max(36, h // 8)
            small = cv2.resize(bgr, (small_w, small_h), interpolation=cv2.INTER_AREA)
            kernel = self._cfg.blur_strength
            if kernel % 2 == 0:
                kernel += 1
            blurred_small = cv2.GaussianBlur(small, (kernel, kernel), 0)
            return _bgr_to_qpixmap(blurred_small)
        except Exception:
            return None

    def _start_fade(self, target_opacity: float, duration_ms: int, hide_on_end: bool = False) -> None:
        self._fade_start_opacity = float(self.windowOpacity())
        self._fade_target_opacity = max(0.0, min(1.0, float(target_opacity)))
        self._fade_start_ts = time.monotonic()
        self._fade_duration_s = max(0.01, duration_ms / 1000.0)
        self._hiding_after_fade = hide_on_end
        self._fade_timer.start()

    def _on_fade_tick(self) -> None:
        t = min(1.0, (time.monotonic() - self._fade_start_ts) / self._fade_duration_s)
        eased = 4.0 * (t ** 3) if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0
        opacity = self._fade_start_opacity + (self._fade_target_opacity - self._fade_start_opacity) * eased
        self.setWindowOpacity(opacity)
        if t >= 1.0:
            self._fade_timer.stop()
            if self._hiding_after_fade:
                self._hiding_after_fade = False
                self.hide()
                self._blurred_pixmap = None
                self._composed_pixmap = None
                self._composed_key = None
                self._threat_side = None
                self.setWindowOpacity(1.0)

    def show_overlay(self, threat_side: str | None) -> None:
        """Show privacy shield with smooth fade-in; captures blur once before visible."""
        self._threat_side = threat_side
        self._hiding_after_fade = False
        self._composed_pixmap = None
        self._composed_key = None
        self.setGeometry(self._screen.geometry())
        if not self.isVisible():
            if self._cfg.privacy_mode == "blur":
                self._blurred_pixmap = self._capture_blurred_background()
            else:
                self._blurred_pixmap = None
            self.setWindowOpacity(0.0)
            self.show()
            self.raise_()
            self._start_fade(1.0, duration_ms=140, hide_on_end=False)
        else:
            self.update()
            self._start_fade(1.0, duration_ms=120, hide_on_end=False)

    def hide_overlay(self, immediate: bool = False) -> None:
        """Fade out privacy shield smoothly and release captured desktop image from memory."""
        if immediate or not self.isVisible():
            self._fade_timer.stop()
            self._hiding_after_fade = False
            if self.isVisible():
                self.hide()
            self._blurred_pixmap = None
            self._composed_pixmap = None
            self._composed_key = None
            self._threat_side = None
            self.setWindowOpacity(1.0)
            return
        if not self._hiding_after_fade:
            self._start_fade(0.0, duration_ms=220, hide_on_end=True)

    def _ensure_composed_pixmap(self) -> QPixmap:
        w, h = max(1, self.width()), max(1, self.height())
        key = (
            w,
            h,
            self._cfg.privacy_mode,
            round(float(self._cfg.overlay_opacity), 2),
            self._threat_side,
            id(self._blurred_pixmap),
        )
        if self._composed_pixmap is not None and self._composed_key == key:
            return self._composed_pixmap

        pm = QPixmap(w, h)
        painter = QPainter(pm)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        rect = pm.rect()
        rw, rh = float(w), float(h)

        if self._cfg.privacy_mode == "blur" and self._blurred_pixmap is not None:
            painter.drawPixmap(rect, self._blurred_pixmap)
            veil_alpha = int(max(85, min(195, self._cfg.overlay_opacity * 155)))
            painter.fillRect(rect, QColor(10, 13, 20, veil_alpha))
        else:
            bg_grad = QLinearGradient(0.0, 0.0, 0.0, rh)
            bg_grad.setColorAt(0.0, QColor("#0B0E15"))
            bg_grad.setColorAt(1.0, QColor("#121622"))
            painter.fillRect(rect, bg_grad)

        # Ambient warm Kove Orange aura behind the frosted glass card
        cx, cy = rw * 0.5, rh * 0.5
        aura_r = max(160.0, min(rw, rh) * 0.42)
        aura = QRadialGradient(QPointF(cx, cy - 10.0), aura_r)
        aura.setColorAt(0.0, QColor(240, 90, 31, 46))
        aura.setColorAt(1.0, QColor(240, 90, 31, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(aura)
        painter.drawEllipse(QPointF(cx, cy - 10.0), aura_r * 1.25, aura_r)

        # Directional edge warning glow when a peeker side is identified
        if self._threat_side == "left":
            edge_grad = QLinearGradient(0.0, 0.0, 140.0, 0.0)
            edge_grad.setColorAt(0.0, QColor(240, 90, 31, 52))
            edge_grad.setColorAt(1.0, QColor(240, 90, 31, 0))
            painter.fillRect(QRectF(0.0, 0.0, 140.0, rh), edge_grad)
        elif self._threat_side == "right":
            edge_grad = QLinearGradient(rw, 0.0, rw - 140.0, 0.0)
            edge_grad.setColorAt(0.0, QColor(240, 90, 31, 52))
            edge_grad.setColorAt(1.0, QColor(240, 90, 31, 0))
            painter.fillRect(QRectF(rw - 140.0, 0.0, 140.0, rh), edge_grad)

        # Frosted glassmorphism card
        card_w = float(min(468, max(320, rect.width() - 80)))
        card_h = 224.0
        card_x = (rw - card_w) / 2.0
        card_y = (rh - card_h) / 2.0
        card_rect = QRectF(card_x, card_y, card_w, card_h)
        radius = 26.0

        # Soft multi-layer ambient drop shadow
        for offset_y, expand, alpha in ((6.0, 2.0, 42), (12.0, 6.0, 22), (18.0, 10.0, 10)):
            shadow_rect = QRectF(
                card_x - expand,
                card_y + offset_y - expand * 0.5,
                card_w + expand * 2.0,
                card_h + expand * 2.0,
            )
            painter.setBrush(QColor(0, 0, 0, alpha))
            painter.drawRoundedRect(shadow_rect, radius + expand * 0.4, radius + expand * 0.4)

        card_path = QPainterPath()
        card_path.addRoundedRect(card_rect, radius, radius)

        painter.save()
        painter.setClipPath(card_path)

        # Translucent frosted glass base fill
        glass_grad = QLinearGradient(card_rect.topLeft(), card_rect.bottomRight())
        glass_grad.setColorAt(0.0, QColor(255, 255, 255, 42))
        glass_grad.setColorAt(0.55, QColor(255, 255, 255, 22))
        glass_grad.setColorAt(1.0, QColor(255, 244, 236, 16))
        painter.fillPath(card_path, glass_grad)

        # Subtle top-left diagonal glass specular sheen
        sheen_grad = QLinearGradient(
            card_rect.topLeft(),
            QPointF(card_x + card_w * 0.45, card_y + card_h * 0.45),
        )
        sheen_grad.setColorAt(0.0, QColor(255, 255, 255, 38))
        sheen_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(card_rect, sheen_grad)

        # Warm Kove Orange bottom-edge inner glow inside the frosted glass
        inner_glow = QRadialGradient(QPointF(card_rect.center().x(), card_rect.bottom()), card_w * 0.55)
        inner_glow.setColorAt(0.0, QColor(240, 90, 31, 42))
        inner_glow.setColorAt(1.0, QColor(240, 90, 31, 0))
        painter.setBrush(inner_glow)
        painter.drawRoundedRect(card_rect, radius, radius)

        painter.restore()

        # Crisp 1.25px specular rim border
        rim_grad = QLinearGradient(card_rect.topLeft(), card_rect.bottomRight())
        rim_grad.setColorAt(0.0, QColor(255, 255, 255, 120))
        rim_grad.setColorAt(0.50, QColor(255, 255, 255, 34))
        rim_grad.setColorAt(1.0, QColor(255, 140, 88, 78))
        painter.setPen(QPen(rim_grad, 1.25))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(card_rect, radius, radius)

        # Top glowing Kove Orange emblem (42x42) with twin watching oval eyes
        badge_size = 42.0
        badge_x = card_x + (card_w - badge_size) / 2.0
        badge_y = card_y + 24.0
        badge_center = QPointF(badge_x + badge_size / 2.0, badge_y + badge_size / 2.0)

        badge_halo = QRadialGradient(badge_center, badge_size * 0.95)
        badge_halo.setColorAt(0.0, QColor(240, 90, 31, 95))
        badge_halo.setColorAt(1.0, QColor(240, 90, 31, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(badge_halo)
        painter.drawEllipse(badge_center, badge_size * 0.9, badge_size * 0.9)

        badge_rect = QRectF(badge_x, badge_y, badge_size, badge_size)
        badge_grad = QLinearGradient(badge_rect.topLeft(), badge_rect.bottomLeft())
        badge_grad.setColorAt(0.0, QColor("#FF7A3D"))
        badge_grad.setColorAt(1.0, QColor("#F05A1F"))
        painter.setPen(QPen(QColor(255, 255, 255, 110), 1.0))
        painter.setBrush(badge_grad)
        painter.drawEllipse(badge_rect)

        gaze_shift = -2.0 if self._threat_side == "left" else (2.0 if self._threat_side == "right" else 0.0)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#FFFFFF"))
        for dx in (-5.2, 5.2):
            ex = badge_center.x() + dx + gaze_shift
            ey = badge_center.y()
            painter.drawRoundedRect(QRectF(ex - 2.4, ey - 4.4, 4.8, 8.8), 2.4, 2.4)

        # Eyebrow label
        eyebrow_font = QFont("Segoe UI", 8, QFont.DemiBold)
        eyebrow_font.setLetterSpacing(QFont.PercentageSpacing, 118)
        painter.setFont(eyebrow_font)
        painter.setPen(QColor("#FFA072"))
        painter.drawText(
            QRectF(card_x + 24.0, card_y + 74.0, card_w - 48.0, 16.0),
            Qt.AlignCenter,
            "KOVE GUARD AI",
        )

        # Crisp headline
        title_font = QFont("Segoe UI", 16, QFont.Bold)
        painter.setFont(title_font)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(
            QRectF(card_x + 24.0, card_y + 92.0, card_w - 48.0, 32.0),
            Qt.AlignCenter,
            "Layar Dilindungi",
        )

        # Subtitle
        sub_font = QFont("Segoe UI", 10)
        painter.setFont(sub_font)
        painter.setPen(QColor(241, 245, 249, 200))
        painter.drawText(
            QRectF(card_x + 32.0, card_y + 126.0, card_w - 64.0, 38.0),
            Qt.AlignCenter | Qt.TextWordWrap,
            _threat_subtitle(self._threat_side),
        )

        # Shortcut frosted glass pill
        pill_w = min(290.0, card_w - 56.0)
        pill_h = 28.0
        pill_x = card_x + (card_w - pill_w) / 2.0
        pill_y = card_y + 174.0
        pill_rect = QRectF(pill_x, pill_y, pill_w, pill_h)
        painter.setPen(QPen(QColor(255, 255, 255, 42), 1.0))
        painter.setBrush(QColor(255, 255, 255, 20))
        painter.drawRoundedRect(pill_rect, 14.0, 14.0)

        hint_font = QFont("Segoe UI", 9, QFont.DemiBold)
        painter.setFont(hint_font)
        painter.setPen(QColor("#FFD4BE"))
        painter.drawText(
            pill_rect,
            Qt.AlignCenter,
            "Tekan Ctrl+Alt+K untuk jeda sementara",
        )
        painter.end()

        self._composed_pixmap = pm
        self._composed_key = key
        return pm

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._ensure_composed_pixmap())


class PrivacyOverlayManager(QObject):
    """Synchronizes privacy overlays across all connected monitors."""

    def __init__(self, cfg: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self._cfg = cfg.normalized()
        self._overlays: list[ScreenBlurOverlay] = []
        self._active = False
        self._threat_side: str | None = None

        app = QGuiApplication.instance()
        if app is not None:
            app.screenAdded.connect(lambda _s: self._rebuild_overlays())
            app.screenRemoved.connect(lambda _s: self._rebuild_overlays())
        self._rebuild_overlays()

    def _rebuild_overlays(self) -> None:
        for overlay in self._overlays:
            overlay.hide_overlay(immediate=True)
            overlay.deleteLater()
        self._overlays = [ScreenBlurOverlay(screen, self._cfg) for screen in QGuiApplication.screens()]
        if self._active:
            for overlay in self._overlays:
                overlay.show_overlay(self._threat_side)

    def apply_config(self, cfg: AppConfig) -> None:
        self._cfg = cfg.normalized()
        for overlay in self._overlays:
            overlay.apply_config(self._cfg)

    def set_active(self, active: bool, threat_side: str | None = None) -> None:
        next_active = bool(active)
        if next_active == self._active and (not next_active or threat_side == self._threat_side):
            return
        self._active = next_active
        self._threat_side = threat_side
        if self._active:
            for overlay in self._overlays:
                overlay.show_overlay(threat_side)
        else:
            for overlay in self._overlays:
                overlay.hide_overlay()

    def shutdown(self) -> None:
        self._active = False
        for overlay in self._overlays:
            overlay.hide_overlay(immediate=True)
            overlay.close()
