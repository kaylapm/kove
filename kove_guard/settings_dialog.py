"""User settings dialog for Kove Guard AI."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QSlider,
    QSpinBox,
    QVBoxLayout,
)
from PySide6.QtCore import Qt

from kove_guard.config import AppConfig


class SettingsDialog(QDialog):
    """Modal configuration dialog saving directly to AppConfig."""

    config_saved = Signal(object)  # AppConfig

    def __init__(self, cfg: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Pengaturan — Kove Guard AI")
        self.setMinimumWidth(420)
        self._base_cfg = cfg.normalized()

        root = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self._trigger_spin = QDoubleSpinBox()
        self._trigger_spin.setRange(0.3, 5.0)
        self._trigger_spin.setSingleStep(0.1)
        self._trigger_spin.setSuffix(" detik")
        form.addRow("Durasi pemicu ancaman:", self._trigger_spin)

        self._cooldown_spin = QDoubleSpinBox()
        self._cooldown_spin.setRange(0.2, 3.0)
        self._cooldown_spin.setSingleStep(0.1)
        self._cooldown_spin.setSuffix(" detik")
        form.addRow("Jeda hilang blur (cooldown):", self._cooldown_spin)

        self._yaw_spin = QDoubleSpinBox()
        self._yaw_spin.setRange(15.0, 60.0)
        self._yaw_spin.setSingleStep(1.0)
        self._yaw_spin.setSuffix(" °")
        form.addRow("Toleransi sudut horizontal (Yaw):", self._yaw_spin)

        self._pitch_spin = QDoubleSpinBox()
        self._pitch_spin.setRange(15.0, 50.0)
        self._pitch_spin.setSingleStep(1.0)
        self._pitch_spin.setSuffix(" °")
        form.addRow("Toleransi sudut vertikal (Pitch):", self._pitch_spin)

        self._mode_combo = QComboBox()
        self._mode_combo.addItem("Blur Layar (Frosted Glass)", "blur")
        self._mode_combo.addItem("Layar Gelap Penuh", "dark")
        form.addRow("Mode proteksi layar:", self._mode_combo)

        self._blur_slider = QSlider(Qt.Horizontal)
        self._blur_slider.setRange(15, 75)
        self._blur_slider.setSingleStep(2)
        self._blur_value_label = QLabel()
        self._blur_slider.valueChanged.connect(
            lambda v: self._blur_value_label.setText(f"Kekuatan blur: {v}")
        )
        form.addRow(self._blur_value_label, self._blur_slider)

        self._fps_spin = QSpinBox()
        self._fps_spin.setRange(4, 20)
        self._fps_spin.setSuffix(" FPS")
        form.addRow("Kecepatan deteksi kamera:", self._fps_spin)

        self._cam_spin = QSpinBox()
        self._cam_spin.setRange(0, 4)
        form.addRow("Indeks kamera:", self._cam_spin)

        self._indicator_check = QCheckBox("Tampilkan indikator kamera aktif di layar")
        form.addRow("", self._indicator_check)

        self._strict_check = QCheckBox(
            "Mode ketat: blur jika ada wajah kedua (tanpa cek arah pandang)"
        )
        form.addRow("", self._strict_check)

        self._autostart_check = QCheckBox("Jalankan otomatis saat Windows mulai")
        form.addRow("", self._autostart_check)

        root.addLayout(form)

        note = QLabel("Semua pemrosesan kamera berjalan 100% lokal tanpa internet.")
        note.setStyleSheet("color: #64748B; font-size: 11px; margin-top: 6px;")
        root.addWidget(note)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Simpan")
        buttons.button(QDialogButtonBox.Cancel).setText("Batal")
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self.load_from_config(self._base_cfg)

    def load_from_config(self, cfg: AppConfig) -> None:
        normalized = cfg.normalized()
        self._base_cfg = normalized
        self._trigger_spin.setValue(normalized.trigger_seconds)
        self._cooldown_spin.setValue(normalized.cooldown_seconds)
        self._yaw_spin.setValue(normalized.max_yaw_deg)
        self._pitch_spin.setValue(normalized.max_pitch_deg)
        idx = self._mode_combo.findData(normalized.privacy_mode)
        self._mode_combo.setCurrentIndex(max(0, idx))
        self._blur_slider.setValue(normalized.blur_strength)
        self._blur_value_label.setText(f"Kekuatan blur: {normalized.blur_strength}")
        self._fps_spin.setValue(normalized.target_fps)
        self._cam_spin.setValue(normalized.camera_index)
        self._indicator_check.setChecked(normalized.show_camera_indicator)
        self._strict_check.setChecked(normalized.strict_mode)
        self._autostart_check.setChecked(normalized.start_with_windows)

    def _on_save(self) -> None:
        updated = AppConfig(
            enabled=self._base_cfg.enabled,
            camera_index=self._cam_spin.value(),
            target_fps=self._fps_spin.value(),
            max_num_faces=self._base_cfg.max_num_faces,
            trigger_seconds=self._trigger_spin.value(),
            cooldown_seconds=self._cooldown_spin.value(),
            grace_miss_seconds=self._base_cfg.grace_miss_seconds,
            max_yaw_deg=self._yaw_spin.value(),
            max_pitch_deg=self._pitch_spin.value(),
            max_iris_offset=self._base_cfg.max_iris_offset,
            min_detection_confidence=self._base_cfg.min_detection_confidence,
            strict_mode=self._strict_check.isChecked(),
            privacy_mode=self._mode_combo.currentData(),
            blur_strength=self._blur_slider.value(),
            overlay_opacity=self._base_cfg.overlay_opacity,
            show_camera_indicator=self._indicator_check.isChecked(),
            start_with_windows=self._autostart_check.isChecked(),
        ).normalized()
        self.config_saved.emit(updated)
        self.accept()
