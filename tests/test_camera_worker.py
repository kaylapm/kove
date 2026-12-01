"""Regression tests verifying CameraWorker sleeps cleanly without signal floods when paused."""

from __future__ import annotations

import threading
import time

from PySide6.QtWidgets import QApplication

from kove_guard.camera import CameraWorker
from kove_guard.config import AppConfig


def test_paused_camera_worker_does_not_flood_signals() -> None:
    app = QApplication.instance() or QApplication([])
    worker = CameraWorker(AppConfig(enabled=False))

    decisions: list[object] = []
    postures: list[object] = []
    statuses: list[str] = []

    worker.decision_ready.connect(decisions.append)
    worker.posture_ready.connect(postures.append)
    worker.status_changed.connect(statuses.append)

    worker.start()
    time.sleep(0.22)
    worker.stop()
    assert worker.wait(2000) is True
    app.processEvents()

    assert len(decisions) <= 2
    assert len(postures) <= 2
    assert "PAUSED" in statuses


def test_interruptible_sleep_sleeps_when_paused_and_wakes_on_resume() -> None:
    worker = CameraWorker(AppConfig(enabled=False))

    t0 = time.monotonic()
    worker._interruptible_sleep(0.12, wake_on_pause=False, wake_on_resume=True)
    elapsed_paused = time.monotonic() - t0
    assert elapsed_paused >= 0.08

    timer = threading.Timer(0.03, lambda: worker.set_monitoring(True))
    timer.start()
    try:
        t1 = time.monotonic()
        worker._interruptible_sleep(0.30, wake_on_pause=False, wake_on_resume=True)
        elapsed_resumed = time.monotonic() - t1
    finally:
        timer.cancel()

    assert elapsed_resumed < 0.15
