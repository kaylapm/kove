"""Live calibration and debug preview window."""

from __future__ import annotations

import cv2
import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QVBoxLayout, QWidget

from kove_guard.decision import DecisionSnapshot, GuardState
from kove_guard.detector import FrameAnalysis


class PreviewWindow(QWidget):
    """Shows mirrored webcam feed with owner/peeker boxes and gaze progress."""

    visibility_changed = Signal(bool)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Kove Guard AI — Live Preview & Kalibrasi")
        self.resize(700, 560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        self._video_label = QLabel("Menunggu frame webcam...\nPastikan proteksi dalam status Aktif.")
        self._video_label.setAlignment(Qt.AlignCenter)
        self._video_label.setMinimumSize(640, 440)
        self._video_label.setStyleSheet(
            "QLabel { background-color: #0F172A; color: #94A3B8; "
            "border-radius: 10px; font-family: 'Segoe UI'; font-size: 13px; }"
        )
        layout.addWidget(self._video_label, stretch=1)

        footer = QHBoxLayout()
        footer.setSpacing(12)

        self._status_label = QLabel("Status: SAFE | Wajah: 0")
        self._status_label.setStyleSheet("font-family: 'Segoe UI'; font-weight: 600; font-size: 12px;")
        footer.addWidget(self._status_label)

        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._progress.setFormat("Durasi Tatapan: 0.00s")
        self._progress.setFixedWidth(240)
        footer.addWidget(self._progress)

        layout.addLayout(footer)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.visibility_changed.emit(True)

    def closeEvent(self, event) -> None:
        self.visibility_changed.emit(False)
        super().closeEvent(event)

    def update_frame(
        self,
        frame_bgr: np.ndarray,
        analysis: FrameAnalysis,
        snapshot: DecisionSnapshot,
    ) -> None:
        """Render annotated mirrored frame and status metrics."""
        if not self.isVisible():
            return

        annotated = cv2.flip(frame_bgr, 1)
        h, w = annotated.shape[:2]

        for face in analysis.faces:
            x_min, y_min, x_max, y_max = face.bbox
            # Mirror X coordinates to match flipped preview image.
            px1 = int((1.0 - x_max) * w)
            px2 = int((1.0 - x_min) * w)
            py1 = int(y_min * h)
            py2 = int(y_max * h)

            if face.is_primary:
                color = (34, 197, 94)  # Green BGR
                tag = "Pemilik"
            elif face.is_looking_at_screen:
                color = (0, 140, 255)  # Orange BGR
                tag = f"Menatap (Y:{face.yaw_deg:+.0f} P:{face.pitch_deg:+.0f})"
            else:
                color = (148, 163, 184)
                tag = f"Lewat (Y:{face.yaw_deg:+.0f} P:{face.pitch_deg:+.0f})"

            cv2.rectangle(annotated, (px1, py1), (px2, py2), color, 2)
            cv2.putText(
                annotated,
                tag,
                (px1, max(20, py1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.52,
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

        state_text = snapshot.state.value
        self._status_label.setText(f"Status: {state_text} | Wajah terdeteksi: {snapshot.face_count}")
        self._progress.setValue(int(snapshot.trigger_progress * 100))
        self._progress.setFormat(f"Durasi Tatapan: {snapshot.gaze_duration:.2f}s")

        if snapshot.state == GuardState.THREAT:
            self._progress.setStyleSheet("QProgressBar::chunk { background-color: #EF4444; }")
        elif snapshot.state == GuardState.WARNING:
            self._progress.setStyleSheet("QProgressBar::chunk { background-color: #F59E0B; }")
        else:
            self._progress.setStyleSheet("QProgressBar::chunk { background-color: #22C55E; }")
