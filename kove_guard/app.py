"""Main PySide6 application controller, system tray menu, Living Notch, and global hotkey."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QCursor, QGuiApplication, QIcon, QPainter, QPixmap, QPolygonF
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from kove_guard.camera import CameraWorker
from kove_guard.config import AppConfig, load_config, save_config, set_windows_autostart
from kove_guard.decision import DecisionSnapshot, GuardState
from kove_guard.notch_window import LivingNotchWindow
from kove_guard.overlay import PrivacyOverlayManager
from kove_guard.posture import PostureSnapshot

WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
HOTKEY_ID_TOGGLE = 0x4B47  # 'KG'
MONITOR_DEFAULTTONEAREST = 2
MONITORINFOF_PRIMARY = 1


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


_WIN32_USER32_CONFIGURED = False


def _configure_win32_user32():
    """Declare explicit 64-bit argtypes/restype on user32 functions to avoid pointer truncation."""
    global _WIN32_USER32_CONFIGURED
    user32 = ctypes.windll.user32
    if not _WIN32_USER32_CONFIGURED:
        user32.GetForegroundWindow.argtypes = []
        user32.GetForegroundWindow.restype = wintypes.HWND

        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        user32.GetWindowThreadProcessId.restype = wintypes.DWORD

        user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.GetClassNameW.restype = ctypes.c_int

        user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        user32.GetWindowRect.restype = wintypes.BOOL

        user32.IsZoomed.argtypes = [wintypes.HWND]
        user32.IsZoomed.restype = wintypes.BOOL

        user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        user32.MonitorFromWindow.restype = wintypes.HMONITOR

        user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MONITORINFO)]
        user32.GetMonitorInfoW.restype = wintypes.BOOL

        user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
        user32.RegisterHotKey.restype = wintypes.BOOL

        user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.UnregisterHotKey.restype = wintypes.BOOL
        _WIN32_USER32_CONFIGURED = True
    return user32


def _is_foreground_fullscreen() -> bool:
    """Return True on Windows when another app's foreground window is fullscreen."""
    if sys.platform != "win32":
        return False
    try:
        user32 = _configure_win32_user32()
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return False

        # Ignore our own process windows.
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == os.getpid():
            return False

        # Ignore desktop / taskbar shell windows.
        cls_buf = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, cls_buf, 64)
        if cls_buf.value in {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}:
            return False

        win_rect = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(win_rect)):
            return False

        monitor = user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST)
        if not monitor:
            return False
        minfo = _MONITORINFO()
        minfo.cbSize = ctypes.sizeof(_MONITORINFO)
        if not user32.GetMonitorInfoW(monitor, ctypes.byref(minfo)):
            return False

        if not (minfo.dwFlags & MONITORINFOF_PRIMARY):
            return False

        if bool(user32.IsZoomed(hwnd)):
            return True

        tol = 8
        mon = minfo.rcMonitor
        if (
            win_rect.left <= mon.left + tol
            and win_rect.top <= mon.top + tol
            and win_rect.right >= mon.right - tol
            and win_rect.bottom >= mon.bottom - tol
        ):
            return True

        work = minfo.rcWork
        return (
            win_rect.left <= work.left + tol
            and win_rect.top <= work.top + tol
            and win_rect.right >= work.right - tol
            and win_rect.bottom >= work.bottom - tol
        )
    except Exception:
        return False


def build_tray_icon(color_hex: str) -> QIcon:
    """Draw a crisp shield icon in memory so no external icon assets are required."""
    size = 64
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)

    shield = QPolygonF(
        [
            QPointF(32, 6),
            QPointF(54, 15),
            QPointF(51, 37),
            QPointF(32, 58),
            QPointF(13, 37),
            QPointF(10, 15),
        ]
    )
    painter.setPen(QColor("#FFFFFF"))
    painter.setBrush(QColor(color_hex))
    painter.drawPolygon(shield)

    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#FFFFFF"))
    painter.drawEllipse(QPointF(32, 30), 7, 7)
    painter.end()
    return QIcon(pixmap)


class WindowsHotkeyFilter(QAbstractNativeEventFilter):
    """Registers Ctrl+Alt+K globally on Windows via user32 RegisterHotKey."""

    def __init__(self, on_trigger) -> None:
        super().__init__()
        self._on_trigger = on_trigger
        self._registered = False

    def register(self) -> bool:
        if sys.platform != "win32" or self._registered:
            return False
        try:
            user32 = _configure_win32_user32()
            ok = user32.RegisterHotKey(
                None,
                HOTKEY_ID_TOGGLE,
                MOD_CONTROL | MOD_ALT,
                ord("K"),
            )
            self._registered = bool(ok)
            return self._registered
        except Exception:
            return False

    def unregister(self) -> None:
        if sys.platform == "win32" and self._registered:
            try:
                user32 = _configure_win32_user32()
                user32.UnregisterHotKey(None, HOTKEY_ID_TOGGLE)
            except Exception:
                pass
            self._registered = False

    def nativeEventFilter(self, event_type, message):
        if sys.platform == "win32":
            try:
                if bytes(event_type) == b"windows_generic_msg":
                    msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
                    if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID_TOGGLE:
                        self._on_trigger()
                        return True, 0
            except Exception:
                return False, 0
        return False, 0


class KoveGuardApp(QObject):
    """Coordinates webcam worker, privacy overlays, tray menu, and Living Notch."""

    quit_requested = Signal()

    def __init__(
        self,
        qt_app: QApplication,
        open_preview: bool = False,
        minimized: bool = False,
        smoke_test: bool = False,
    ) -> None:
        super().__init__()
        self._qt_app = qt_app
        self._smoke_test = smoke_test
        self._shutting_down = False
        self._cfg: AppConfig = load_config()
        self._camera_status = "PAUSED" if not self._cfg.enabled else "ACTIVE"
        self._last_state = GuardState.SAFE if self._cfg.enabled else GuardState.PAUSED
        self._paused_temporarily = False
        self._last_face_count = 0
        self._last_threat_side: str | None = None
        self._last_posture_alert = False
        self._last_real_blur_active = False
        self._session_blur_count = 0
        self._test_blur_active = False
        self._hidden_for_fullscreen = False
        self._last_tray_key: tuple[str, str, str] | None = None

        self._overlay_mgr = PrivacyOverlayManager(self._cfg)

        self._notch = LivingNotchWindow(self._cfg)
        self._notch.toggle_protection_requested.connect(self.toggle_protection)
        self._notch.pause_requested.connect(self.pause_for_minutes)
        self._notch.resume_requested.connect(self.resume_protection)
        self._notch.test_blur_requested.connect(self.trigger_test_blur)
        self._notch.hide_notch_requested.connect(self._hide_notch_from_panel)
        self._notch.config_saved.connect(self._apply_saved_config)
        self._notch.quit_requested.connect(self.shutdown)

        self._pause_timer = QTimer(self)
        self._pause_timer.setSingleShot(True)
        self._pause_timer.timeout.connect(self.resume_protection)

        self._test_blur_timer = QTimer(self)
        self._test_blur_timer.setSingleShot(True)
        self._test_blur_timer.timeout.connect(self._end_test_blur)

        self._fullscreen_timer = QTimer(self)
        self._fullscreen_timer.setInterval(250)
        self._fullscreen_timer.timeout.connect(self._check_fullscreen_auto_hide)

        self._icons = {
            "SAFE": build_tray_icon("#F05A1F"),
            "WARNING": build_tray_icon("#F59E0B"),
            "THREAT": build_tray_icon("#E11D48"),
            "SLEEPING": build_tray_icon("#F59E7A"),
            "PAUSED": build_tray_icon("#B4B4BC"),
        }

        self._tray = QSystemTrayIcon(self._icons["SAFE"], self)
        self._tray.setToolTip("Kove Guard AI — Aktif")
        self._tray.activated.connect(self._on_tray_activated)
        self._build_tray_menu()
        self._tray.show()

        self._hotkey_filter = WindowsHotkeyFilter(self.toggle_protection)
        if not self._smoke_test:
            if self._hotkey_filter.register():
                self._qt_app.installNativeEventFilter(self._hotkey_filter)

        self._worker: CameraWorker | None = None
        if not self._smoke_test:
            self._worker = CameraWorker(self._cfg)
            self._worker.decision_ready.connect(self._on_decision)
            self._worker.posture_ready.connect(self._on_posture)
            self._worker.status_changed.connect(self._on_camera_status)
            self._worker.power_telemetry.connect(self._notch.update_power_telemetry)
            self._worker.preview_ready.connect(self._notch.update_preview_frame)
            self._notch.live_monitor_active_changed.connect(self._worker.set_preview_enabled)
            self._worker.start()
            self._fullscreen_timer.start()

        self._startup_expand_timer = QTimer(self)
        self._startup_expand_timer.setSingleShot(True)
        self._startup_expand_timer.setInterval(120)
        target_tab = 1 if open_preview else 0
        self._startup_expand_timer.timeout.connect(lambda: self.open_window(target_tab))

        self._sync_notch_visibility()
        self._sync_status_ui()

        if not self._smoke_test and not open_preview:
            self._check_fullscreen_auto_hide()

        if open_preview and not self._smoke_test and not minimized:
            self._startup_expand_timer.start()

    def _build_tray_menu(self) -> None:
        menu = QMenu()

        self._status_action = QAction("Status: Aktif", menu)
        self._status_action.setEnabled(False)
        menu.addAction(self._status_action)

        open_app = QAction("Buka Living Notch", menu)
        open_app.triggered.connect(lambda: self.open_window(0))
        menu.addAction(open_app)
        menu.addSeparator()

        self._toggle_action = QAction("Nonaktifkan Proteksi (Ctrl+Alt+K)", menu)
        self._toggle_action.triggered.connect(self.toggle_protection)
        menu.addAction(self._toggle_action)

        pause_menu = menu.addMenu("Jeda Sementara")
        pause_15 = QAction("15 Menit", pause_menu)
        pause_15.triggered.connect(lambda: self.pause_for_minutes(15))
        pause_menu.addAction(pause_15)

        pause_60 = QAction("1 Jam", pause_menu)
        pause_60.triggered.connect(lambda: self.pause_for_minutes(60))
        pause_menu.addAction(pause_60)

        resume_now = QAction("Lanjutkan Sekarang", pause_menu)
        resume_now.triggered.connect(self.resume_protection)
        pause_menu.addAction(resume_now)

        menu.addSeparator()

        live_action = QAction("Live Monitor", menu)
        live_action.triggered.connect(lambda: self.open_window(1))
        menu.addAction(live_action)

        self._notch_visible_action = QAction("Tampilkan Living Notch", menu)
        self._notch_visible_action.setCheckable(True)
        self._notch_visible_action.setChecked(self._cfg.show_camera_indicator)
        self._notch_visible_action.toggled.connect(self._set_notch_enabled)
        menu.addAction(self._notch_visible_action)

        settings_action = QAction("Pengaturan...", menu)
        settings_action.triggered.connect(lambda: self.open_window(2))
        menu.addAction(settings_action)

        menu.addSeparator()
        quit_action = QAction("Keluar", menu)
        quit_action.triggered.connect(self.shutdown)
        menu.addAction(quit_action)

        self._tray.setContextMenu(menu)

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (QSystemTrayIcon.DoubleClick, QSystemTrayIcon.Trigger):
            if self._notch.isVisible() and self._notch.is_expanded():
                self._notch.collapse()
            else:
                self.open_window(0)

    def open_window(self, tab_index: int = 0) -> None:
        self._hidden_for_fullscreen = False
        self._notch.expand(tab_index)

    def _sync_notch_visibility(self) -> None:
        if self._smoke_test:
            self._notch.hide()
            return
        if self._cfg.show_camera_indicator and not self._hidden_for_fullscreen:
            if not self._notch.isVisible():
                self._notch.show()
        elif not self._notch.is_expanded():
            self._notch.hide()

    def _is_cursor_at_top_notch_zone(self) -> bool:
        pos = QCursor.pos()
        if self._notch.isVisible() and self._notch.geometry().adjusted(-4, 0, 4, 6).contains(pos):
            return True
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return False
        geo = screen.availableGeometry()
        return geo.top() <= pos.y() <= geo.top() + 8 and abs(pos.x() - geo.center().x()) <= 68

    def _check_fullscreen_auto_hide(self) -> None:
        if self._smoke_test or self._shutting_down:
            return
        if self._hidden_for_fullscreen:
            self._hidden_for_fullscreen = False
            self._sync_notch_visibility()
        if (
            not self._cfg.auto_hide_fullscreen
            or not self._cfg.show_camera_indicator
            or self._notch.is_expanded()
            or self._notch._anim_active
        ):
            self._notch.set_peek_bar(False)
            return

        alert_active = bool(
            self._cfg.enabled
            and (self._last_posture_alert or self._last_state in (GuardState.WARNING, GuardState.THREAT))
        )
        should_peek = (
            _is_foreground_fullscreen()
            and not alert_active
            and not self._last_real_blur_active
        )
        self._notch.set_peek_bar(should_peek)

    def _hide_notch_from_panel(self) -> None:
        self._notch_visible_action.setChecked(False)
        self._tray.showMessage(
            "Kove Guard AI",
            "Living Notch disembunyikan. Klik kanan ikon di System Tray untuk menampilkan lagi.",
            QSystemTrayIcon.Information,
            2500,
        )

    def _set_notch_enabled(self, checked: bool) -> None:
        self._cfg.show_camera_indicator = bool(checked)
        self._hidden_for_fullscreen = False
        save_config(self._cfg)
        self._notch.load_config(self._cfg)
        self._sync_notch_visibility()

    def trigger_test_blur(self, seconds: float = 3.0) -> None:
        """Show privacy overlay briefly so the user can preview the blur shield."""
        self._test_blur_active = True
        self._overlay_mgr.set_active(True, "center")
        self._test_blur_timer.start(int(max(1.0, seconds) * 1000))

    def _end_test_blur(self) -> None:
        self._test_blur_active = False
        if not (self._cfg.enabled and self._last_real_blur_active):
            self._overlay_mgr.set_active(False)

    def toggle_protection(self) -> None:
        """Toggle protection between enabled and paused/disabled."""
        if self._test_blur_active:
            self._test_blur_timer.stop()
            self._test_blur_active = False
        self._pause_timer.stop()
        self._paused_temporarily = False
        self._cfg.enabled = not self._cfg.enabled
        save_config(self._cfg)
        if not self._cfg.enabled:
            self._last_real_blur_active = False
            self._overlay_mgr.set_active(False)
            self._last_state = GuardState.PAUSED
            self._camera_status = "PAUSED"
            self._last_face_count = 0
            self._last_threat_side = None
            self._last_posture_alert = False
        else:
            self._last_state = GuardState.SAFE
            self._camera_status = "ACTIVE"
            self._notch.trigger_wake_pulse()
        if self._worker is not None:
            self._worker.set_monitoring(self._cfg.enabled)
        self._sync_status_ui()

    def pause_for_minutes(self, minutes: int) -> None:
        """Temporarily pause camera monitoring for the requested duration."""
        self._test_blur_timer.stop()
        self._test_blur_active = False
        self._paused_temporarily = True
        self._cfg.enabled = False
        self._last_real_blur_active = False
        self._overlay_mgr.set_active(False)
        self._last_state = GuardState.PAUSED
        self._camera_status = "PAUSED"
        self._last_face_count = 0
        self._last_threat_side = None
        self._last_posture_alert = False
        if self._worker is not None:
            self._worker.set_monitoring(False)
        self._pause_timer.start(minutes * 60 * 1000)
        self._sync_status_ui()

    def resume_protection(self) -> None:
        """Resume camera monitoring immediately."""
        self._pause_timer.stop()
        self._paused_temporarily = False
        self._cfg.enabled = True
        save_config(self._cfg)
        self._last_state = GuardState.SAFE
        self._camera_status = "ACTIVE"
        self._notch.trigger_wake_pulse()
        if self._worker is not None:
            self._worker.set_monitoring(True)
        self._sync_status_ui()

    def _apply_saved_config(self, new_cfg: AppConfig) -> None:
        prev_autostart = self._cfg.start_with_windows
        self._cfg = new_cfg.normalized()
        self._hidden_for_fullscreen = False
        save_config(self._cfg)

        if self._cfg.start_with_windows != prev_autostart:
            set_windows_autostart(self._cfg.start_with_windows)

        self._overlay_mgr.apply_config(self._cfg)
        self._notch.load_config(self._cfg)
        if self._worker is not None:
            self._worker.update_config(self._cfg)

        self._notch_visible_action.blockSignals(True)
        self._notch_visible_action.setChecked(self._cfg.show_camera_indicator)
        self._notch_visible_action.blockSignals(False)
        self._sync_notch_visibility()
        self._sync_status_ui()

    def _on_decision(self, snapshot: DecisionSnapshot) -> None:
        if self._shutting_down:
            return
        self._last_state = snapshot.state
        self._last_face_count = snapshot.face_count
        self._last_threat_side = snapshot.threat_side
        real_blur = bool(self._cfg.enabled and snapshot.blur_active)
        if real_blur and not self._last_real_blur_active:
            self._session_blur_count += 1
        self._last_real_blur_active = real_blur

        if real_blur:
            self._overlay_mgr.set_active(True, snapshot.threat_side)
        elif not self._test_blur_active:
            self._overlay_mgr.set_active(False)
        self._sync_status_ui()

    def _on_posture(self, snapshot: PostureSnapshot) -> None:
        if self._shutting_down:
            return
        self._last_posture_alert = bool(self._cfg.enabled and snapshot.reminder_active)
        self._sync_status_ui()

    def _on_camera_status(self, status: str) -> None:
        if self._shutting_down:
            return
        prev_status = self._camera_status
        self._camera_status = status
        if status == "CAMERA_BUSY" and prev_status != "CAMERA_BUSY":
            self._last_real_blur_active = False
            self._last_posture_alert = False
            if not self._test_blur_active:
                self._overlay_mgr.set_active(False)
            self._tray.showMessage(
                "Kove Guard AI",
                "Webcam sedang digunakan aplikasi lain. Proteksi dijeda sementara.",
                QSystemTrayIcon.Information,
                3000,
            )
        self._sync_status_ui()

    def _sync_status_ui(self) -> None:
        if self._shutting_down:
            return
        if not self._cfg.enabled:
            icon_key = "PAUSED"
            status_text = "Dijeda sementara" if self._paused_temporarily else "Nonaktif"
            toggle_text = "Aktifkan Proteksi (Ctrl+Alt+K)"
        elif self._camera_status == "CAMERA_BUSY":
            icon_key = "PAUSED"
            status_text = "Kamera sibuk (dipakai aplikasi lain)"
            toggle_text = "Nonaktifkan Proteksi (Ctrl+Alt+K)"
        elif self._camera_status == "SLEEPING":
            icon_key = "SLEEPING"
            status_text = "Hemat Daya (Tidur)"
            toggle_text = "Nonaktifkan Proteksi (Ctrl+Alt+K)"
        elif self._last_state == GuardState.THREAT:
            icon_key = "THREAT"
            status_text = "Pengintip terdeteksi!"
            toggle_text = "Nonaktifkan Proteksi (Ctrl+Alt+K)"
        elif self._last_state == GuardState.WARNING:
            icon_key = "WARNING"
            status_text = "Mengawasi wajah kedua..."
            toggle_text = "Nonaktifkan Proteksi (Ctrl+Alt+K)"
        elif self._last_posture_alert:
            icon_key = "WARNING"
            status_text = "Pengingat postur: terlalu nunduk"
            toggle_text = "Nonaktifkan Proteksi (Ctrl+Alt+K)"
        else:
            icon_key = "SAFE"
            status_text = "Aktif (Aman)"
            toggle_text = "Nonaktifkan Proteksi (Ctrl+Alt+K)"

        tray_key = (icon_key, status_text, toggle_text)
        if tray_key != self._last_tray_key:
            self._last_tray_key = tray_key
            self._tray.setIcon(self._icons[icon_key])
            self._tray.setToolTip(f"Kove Guard AI — {status_text}")
            self._status_action.setText(f"Status: {status_text}")
            self._toggle_action.setText(toggle_text)

        self._notch.update_status(
            state=self._last_state,
            camera_status=self._camera_status,
            enabled=self._cfg.enabled,
            paused_temporarily=self._paused_temporarily,
            face_count=self._last_face_count,
            blur_count=self._session_blur_count,
            threat_side=self._last_threat_side,
            posture_alert=self._last_posture_alert,
        )

    def shutdown(self) -> None:
        """Stop background threads, release camera, and close UI cleanly (idempotent)."""
        if self._shutting_down:
            return
        self._shutting_down = True

        self._startup_expand_timer.stop()
        self._pause_timer.stop()
        self._test_blur_timer.stop()
        self._fullscreen_timer.stop()
        if self._worker is not None:
            self._worker.stop()
            self._worker.wait(3000)
            self._worker = None
        self._overlay_mgr.shutdown()
        self._notch.prepare_for_quit()
        self._hotkey_filter.unregister()
        self._tray.hide()
        self.quit_requested.emit()
        self._qt_app.quit()
