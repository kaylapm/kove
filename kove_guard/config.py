"""Application configuration persistence and Windows autostart helpers."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
import json
import os
from pathlib import Path
import sys


@dataclass
class AppConfig:
    """User-configurable runtime settings for Kove Guard AI."""

    enabled: bool = True
    camera_index: int = 0
    target_fps: int = 10
    max_num_faces: int = 5
    trigger_seconds: float = 1.0
    cooldown_seconds: float = 0.8
    grace_miss_seconds: float = 0.25
    max_yaw_deg: float = 32.0
    max_pitch_deg: float = 28.0
    max_iris_offset: float = 0.22
    min_detection_confidence: float = 0.35
    strict_mode: bool = False
    privacy_mode: str = "blur"  # "blur" or "dark"
    blur_strength: int = 35
    overlay_opacity: float = 0.85
    show_camera_indicator: bool = True
    auto_hide_fullscreen: bool = True
    start_with_windows: bool = False
    power_mode: str = "adaptive"  # "adaptive", "performance", or "interval"
    eco_fps: int = 2
    interval_seconds: int = 15
    posture_reminder_enabled: bool = True
    posture_max_pitch_deg: float = 10.0
    posture_trigger_seconds: float = 2.5
    posture_notify_cooldown_seconds: float = 30.0
    config_version: int = 2

    def normalized(self) -> AppConfig:
        """Return a clamped copy with safe runtime bounds."""
        blur_strength = max(15, min(75, int(self.blur_strength)))
        if blur_strength % 2 == 0:
            blur_strength += 1
        privacy_mode = self.privacy_mode if self.privacy_mode in {"blur", "dark"} else "blur"
        power_mode = (
            self.power_mode
            if self.power_mode in {"adaptive", "performance", "interval"}
            else "adaptive"
        )
        return AppConfig(
            enabled=bool(self.enabled),
            camera_index=max(0, min(10, int(self.camera_index))),
            target_fps=max(4, min(20, int(self.target_fps))),
            max_num_faces=max(2, min(10, int(self.max_num_faces))),
            trigger_seconds=max(0.2, min(10.0, float(self.trigger_seconds))),
            cooldown_seconds=max(0.1, min(10.0, float(self.cooldown_seconds))),
            grace_miss_seconds=max(0.0, min(2.0, float(self.grace_miss_seconds))),
            max_yaw_deg=max(10.0, min(70.0, float(self.max_yaw_deg))),
            max_pitch_deg=max(10.0, min(60.0, float(self.max_pitch_deg))),
            max_iris_offset=max(0.05, min(0.5, float(self.max_iris_offset))),
            min_detection_confidence=max(0.15, min(0.90, float(self.min_detection_confidence))),
            strict_mode=bool(self.strict_mode),
            privacy_mode=privacy_mode,
            blur_strength=blur_strength,
            overlay_opacity=max(0.3, min(1.0, float(self.overlay_opacity))),
            show_camera_indicator=bool(self.show_camera_indicator),
            auto_hide_fullscreen=bool(self.auto_hide_fullscreen),
            start_with_windows=bool(self.start_with_windows),
            power_mode=power_mode,
            eco_fps=max(1, min(5, int(self.eco_fps))),
            interval_seconds=max(5, min(120, int(self.interval_seconds))),
            posture_reminder_enabled=bool(self.posture_reminder_enabled),
            posture_max_pitch_deg=max(6.0, min(35.0, float(self.posture_max_pitch_deg))),
            posture_trigger_seconds=max(1.5, min(60.0, float(self.posture_trigger_seconds))),
            posture_notify_cooldown_seconds=max(
                10.0, min(300.0, float(self.posture_notify_cooldown_seconds))
            ),
            config_version=max(1, int(self.config_version)),
        )


def default_config_path() -> Path:
    """Return the default per-user configuration file path."""
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "KoveGuard" / "config.json"
    return Path.home() / ".kove_guard" / "config.json"


def load_config(path: Path | None = None) -> AppConfig:
    """Load config from JSON, falling back to defaults on missing or invalid files."""
    target = path or default_config_path()
    try:
        if not target.exists():
            return AppConfig()
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return AppConfig()
    if not isinstance(raw, dict):
        return AppConfig()

    valid_keys = {f.name for f in fields(AppConfig)}
    filtered = {k: v for k, v in raw.items() if k in valid_keys}
    needs_migration = int(raw.get("config_version", 1)) < 2
    if needs_migration:
        filtered["posture_max_pitch_deg"] = AppConfig.posture_max_pitch_deg
        filtered["posture_trigger_seconds"] = AppConfig.posture_trigger_seconds
        filtered["config_version"] = 2
    try:
        cfg = AppConfig(**filtered).normalized()
    except (TypeError, ValueError):
        return AppConfig()
    if needs_migration:
        save_config(cfg, target)
    return cfg


def save_config(cfg: AppConfig, path: Path | None = None) -> None:
    """Persist normalized configuration to disk as UTF-8 JSON."""
    target = path or default_config_path()
    normalized = cfg.normalized()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(asdict(normalized), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except OSError:
        pass


def set_windows_autostart(enabled: bool, app_name: str = "KoveGuardAI") -> bool:
    """Register or remove Kove Guard AI from the current user's Windows Run key."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        run_key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key_path, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                if getattr(sys, "frozen", False):
                    command = f'"{sys.executable}"'
                else:
                    main_script = Path(__file__).resolve().parent.parent / "main.py"
                    command = f'"{sys.executable}" "{main_script}"'
                winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, command)
            else:
                try:
                    winreg.DeleteValue(key, app_name)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False
