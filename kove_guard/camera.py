"""Background webcam capture and inference worker thread with adaptive power modes."""

from __future__ import annotations

import threading
import time

import cv2
from PySide6.QtCore import QThread, Signal

from kove_guard.config import AppConfig
from kove_guard.decision import DecisionSnapshot, GuardState, ThreatStateMachine
from kove_guard.detector import FaceGazeDetector, FrameAnalysis
from kove_guard.posture import PostureMonitor, PostureSnapshot


class CameraWorker(QThread):
    """Reads webcam frames in RAM, runs FaceGazeDetector, and manages power saving."""

    decision_ready = Signal(object)  # DecisionSnapshot
    posture_ready = Signal(object)   # PostureSnapshot
    status_changed = Signal(str)     # "ACTIVE" | "SLEEPING" | "PAUSED" | "CAMERA_BUSY" | "STOPPED"
    preview_ready = Signal(object, object, object)  # frame_bgr, FrameAnalysis, DecisionSnapshot
    power_telemetry = Signal(float, str)  # effective_fps, status_label

    def __init__(self, cfg: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self._lock = threading.Lock()
        self._cfg = cfg.normalized()
        self._monitoring = bool(self._cfg.enabled)
        self._preview_enabled = False
        self._stop_requested = False
        self._reopen_camera = False
        self._last_status: str | None = None
        self._last_telemetry: tuple[float, str] | None = None

    def set_monitoring(self, enabled: bool) -> None:
        """Enable or pause camera monitoring; releases webcam when disabled."""
        with self._lock:
            self._monitoring = bool(enabled)

    def set_preview_enabled(self, enabled: bool) -> None:
        """Enable or disable emitting live BGR frames for the Live Monitor."""
        with self._lock:
            self._preview_enabled = bool(enabled)

    def update_config(self, cfg: AppConfig) -> None:
        """Apply updated config safely on the next loop iteration."""
        normalized = cfg.normalized()
        with self._lock:
            if normalized.camera_index != self._cfg.camera_index:
                self._reopen_camera = True
            self._cfg = normalized

    def stop(self) -> None:
        """Request clean shutdown of the background capture loop."""
        with self._lock:
            self._stop_requested = True

    def _emit_status(self, status: str) -> None:
        if status != self._last_status:
            self._last_status = status
            self.status_changed.emit(status)

    def _emit_telemetry(self, fps: float, label: str) -> None:
        rounded = round(float(fps), 1)
        payload = (rounded, label)
        if payload != self._last_telemetry:
            self._last_telemetry = payload
            self.power_telemetry.emit(rounded, label)

    @staticmethod
    def _open_capture(camera_index: int) -> cv2.VideoCapture | None:
        cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap.release()
            cap = cv2.VideoCapture(camera_index)
        if not cap.isOpened():
            cap.release()
            return None
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap

    def _interruptible_sleep(
        self,
        total_seconds: float,
        wake_on_preview: bool = False,
        expected_power_mode: str | None = None,
        wake_on_pause: bool = True,
        wake_on_resume: bool = False,
    ) -> None:
        deadline = time.monotonic() + max(0.0, total_seconds)
        while True:
            with self._lock:
                if self._stop_requested:
                    return
                if wake_on_pause and not self._monitoring:
                    return
                if wake_on_resume and self._monitoring:
                    return
                if wake_on_preview and self._preview_enabled:
                    return
                if expected_power_mode is not None and self._cfg.power_mode != expected_power_mode:
                    return
            remaining = deadline - time.monotonic()
            if remaining <= 0.0:
                return
            self.msleep(int(min(80.0, max(5.0, remaining * 1000.0))))

    def run(self) -> None:
        """Main worker loop running until stop() is requested."""
        with self._lock:
            cfg = self._cfg

        detector = FaceGazeDetector(cfg)
        state_machine = ThreatStateMachine(
            trigger_seconds=cfg.trigger_seconds,
            cooldown_seconds=cfg.cooldown_seconds,
            grace_miss_seconds=cfg.grace_miss_seconds,
        )
        posture_monitor = PostureMonitor(
            max_pitch_deg=cfg.posture_max_pitch_deg,
            trigger_seconds=cfg.posture_trigger_seconds,
            notify_cooldown_seconds=cfg.posture_notify_cooldown_seconds,
        )
        cap: cv2.VideoCapture | None = None
        consecutive_failures = 0
        last_retry_ts = 0.0
        boost_until_ts = 0.0
        interval_awake_until_ts = 0.0
        interval_sleep_until_ts = 0.0
        paused_emitted = False
        sleeping_emitted = False

        try:
            while True:
                with self._lock:
                    if self._stop_requested:
                        break
                    monitoring = self._monitoring
                    preview = self._preview_enabled
                    cfg = self._cfg
                    reopen = self._reopen_camera
                    self._reopen_camera = False

                detector.update_config(cfg)
                state_machine.update_params(
                    cfg.trigger_seconds,
                    cfg.cooldown_seconds,
                    cfg.grace_miss_seconds,
                )
                posture_monitor.update_params(
                    cfg.posture_max_pitch_deg,
                    cfg.posture_trigger_seconds,
                    cfg.posture_notify_cooldown_seconds,
                )

                if not monitoring:
                    if cap is not None:
                        cap.release()
                        cap = None
                    consecutive_failures = 0
                    boost_until_ts = 0.0
                    interval_awake_until_ts = 0.0
                    interval_sleep_until_ts = 0.0
                    sleeping_emitted = False
                    if not paused_emitted:
                        state_machine.reset()
                        posture_monitor.reset()
                        self._emit_status("PAUSED")
                        self._emit_telemetry(0.0, "Dijeda")
                        self.posture_ready.emit(
                            PostureSnapshot(False, 0.0, False, False, 0.0)
                        )
                        self.decision_ready.emit(
                            DecisionSnapshot(
                                state=GuardState.PAUSED,
                                blur_active=False,
                                gaze_duration=0.0,
                                trigger_progress=0.0,
                                threat_side=None,
                                face_count=0,
                            )
                        )
                        paused_emitted = True
                    self._interruptible_sleep(
                        0.25,
                        wake_on_pause=False,
                        wake_on_resume=True,
                    )
                    continue

                paused_emitted = False
                now = time.monotonic()

                # Interval mode sleep phase: release camera hardware completely until wake time.
                if cfg.power_mode == "interval" and not preview and now < interval_sleep_until_ts:
                    if cap is not None:
                        cap.release()
                        cap = None
                    if not sleeping_emitted:
                        state_machine.reset()
                        posture_monitor.reset()
                        self._emit_status("SLEEPING")
                        self.posture_ready.emit(
                            PostureSnapshot(False, 0.0, False, False, 0.0)
                        )
                        self.decision_ready.emit(
                            DecisionSnapshot(
                                state=GuardState.SAFE,
                                blur_active=False,
                                gaze_duration=0.0,
                                trigger_progress=0.0,
                                threat_side=None,
                                face_count=0,
                            )
                        )
                        sleeping_emitted = True
                    rem = max(1, int(round(interval_sleep_until_ts - now)))
                    self._emit_telemetry(0.0, f"Hemat · Tidur ({rem} dtk)")
                    self._interruptible_sleep(
                        min(0.25, interval_sleep_until_ts - now),
                        wake_on_preview=True,
                        expected_power_mode="interval",
                    )
                    continue

                sleeping_emitted = False

                if reopen and cap is not None:
                    cap.release()
                    cap = None

                if cap is None:
                    if now - last_retry_ts < 3.0 and last_retry_ts > 0.0:
                        self._interruptible_sleep(0.15)
                        continue
                    last_retry_ts = now
                    cap = self._open_capture(cfg.camera_index)
                    if cap is None:
                        state_machine.reset()
                        self._emit_status("CAMERA_BUSY")
                        self._emit_telemetry(0.0, "Kamera Sibuk")
                        self.decision_ready.emit(
                            DecisionSnapshot(
                                state=GuardState.SAFE,
                                blur_active=False,
                                gaze_duration=0.0,
                                trigger_progress=0.0,
                                threat_side=None,
                                face_count=0,
                            )
                        )
                        self._interruptible_sleep(0.20)
                        continue
                    consecutive_failures = 0
                    if cfg.power_mode == "interval":
                        interval_awake_until_ts = time.monotonic() + 3.0

                loop_start = time.monotonic()
                ok, frame_bgr = cap.read()
                if not ok or frame_bgr is None:
                    consecutive_failures += 1
                    if consecutive_failures >= 5:
                        cap.release()
                        cap = None
                        last_retry_ts = time.monotonic()
                        state_machine.reset()
                        self._emit_status("CAMERA_BUSY")
                        self._emit_telemetry(0.0, "Kamera Sibuk")
                        self.decision_ready.emit(
                            DecisionSnapshot(
                                state=GuardState.SAFE,
                                blur_active=False,
                                gaze_duration=0.0,
                                trigger_progress=0.0,
                                threat_side=None,
                                face_count=0,
                            )
                        )
                    self.msleep(60)
                    continue

                consecutive_failures = 0
                self._emit_status("ACTIVE")

                run_mesh_single = preview
                try:
                    analysis: FrameAnalysis = detector.analyze_bgr(
                        frame_bgr,
                        run_mesh_for_single_face=run_mesh_single,
                    )
                    after_ts = time.monotonic()
                    snapshot = state_machine.update(
                        secondary_looking=analysis.secondary_looking,
                        now=after_ts,
                        face_count=len(analysis.faces),
                        threat_side=analysis.threat_side,
                    )
                    if not cfg.posture_reminder_enabled:
                        posture_monitor.reset()
                        posture_snap = PostureSnapshot(False, 0.0, False, False, 0.0)
                    elif analysis.primary_index is not None:
                        owner = analysis.faces[analysis.primary_index]
                        posture_snap = posture_monitor.update(
                            has_owner=True,
                            owner_pitch_deg=owner.pitch_deg,
                            owner_center_y=owner.center_y,
                            now=after_ts,
                        )
                    else:
                        posture_snap = posture_monitor.update(
                            has_owner=False,
                            owner_pitch_deg=0.0,
                            owner_center_y=0.0,
                            now=after_ts,
                        )
                except Exception:
                    self.msleep(80)
                    continue
                self.decision_ready.emit(snapshot)
                self.posture_ready.emit(posture_snap)
                if preview:
                    ph, pw = frame_bgr.shape[:2]
                    if pw > 420:
                        preview_img = cv2.resize(
                            frame_bgr,
                            (420, max(1, int(round(ph * 420 / pw)))),
                            interpolation=cv2.INTER_AREA,
                        )
                    else:
                        preview_img = frame_bgr.copy()
                    self.preview_ready.emit(preview_img, analysis, snapshot)

                if cfg.power_mode == "performance":
                    effective_fps = cfg.target_fps
                    telemetry_label = (
                        f"Live Monitor · {effective_fps} FPS"
                        if preview
                        else f"Performa · {effective_fps} FPS"
                    )
                elif cfg.power_mode == "interval":
                    effective_fps = cfg.target_fps
                    if len(analysis.faces) >= 2 or snapshot.blur_active or preview:
                        interval_awake_until_ts = after_ts + 3.0
                        telemetry_label = (
                            f"Live Monitor · {effective_fps} FPS"
                            if preview
                            else f"Hemat · Memantau ({effective_fps} FPS)"
                        )
                    elif after_ts >= interval_awake_until_ts:
                        cap.release()
                        cap = None
                        interval_sleep_until_ts = after_ts + cfg.interval_seconds
                        state_machine.reset()
                        self._emit_status("SLEEPING")
                        self._emit_telemetry(0.0, f"Hemat · Tidur ({cfg.interval_seconds} dtk)")
                        continue
                    else:
                        rem_scan = max(1, int(round(interval_awake_until_ts - after_ts)))
                        telemetry_label = f"Hemat · Scan ({rem_scan} dtk)"
                else:
                    # Adaptive mode: 2 FPS eco when 0-1 face; boost to target_fps when 2+ faces or preview.
                    if len(analysis.faces) >= 2 or snapshot.blur_active or preview:
                        boost_until_ts = after_ts + 5.0
                    if after_ts < boost_until_ts:
                        effective_fps = cfg.target_fps
                        telemetry_label = (
                            f"Live Monitor · {effective_fps} FPS"
                            if preview
                            else f"Adaptif · Boost {effective_fps} FPS"
                        )
                    elif posture_snap.is_slouching and not preview:
                        effective_fps = max(cfg.eco_fps, 5)
                        telemetry_label = f"Adaptif · Cek Postur {effective_fps} FPS"
                    else:
                        effective_fps = cfg.eco_fps
                        telemetry_label = f"Adaptif · Eco {effective_fps} FPS"

                self._emit_telemetry(effective_fps, telemetry_label)

                frame_interval = 1.0 / max(1, effective_fps)
                elapsed = time.monotonic() - loop_start
                sleep_seconds = max(0.005, frame_interval - elapsed)
                self._interruptible_sleep(
                    sleep_seconds,
                    wake_on_preview=True,
                    expected_power_mode=cfg.power_mode,
                )
        finally:
            if cap is not None:
                cap.release()
            detector.close()
            self._emit_status("STOPPED")
