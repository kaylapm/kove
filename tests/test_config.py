"""Unit tests for AppConfig normalization and JSON persistence."""

from pathlib import Path

from kove_guard.config import AppConfig, load_config, save_config


def test_config_round_trip(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.json"
    cfg = AppConfig(
        enabled=False,
        camera_index=1,
        target_fps=12,
        trigger_seconds=1.5,
        cooldown_seconds=1.0,
        min_detection_confidence=0.4,
        strict_mode=True,
        power_mode="interval",
        eco_fps=3,
        interval_seconds=45,
        posture_reminder_enabled=False,
        posture_trigger_seconds=8.0,
        privacy_mode="dark",
        blur_strength=44,  # even -> normalized to odd 45
        show_camera_indicator=False,
        auto_hide_fullscreen=False,
    )
    save_config(cfg, cfg_path)
    loaded = load_config(cfg_path)

    assert loaded.enabled is False
    assert loaded.camera_index == 1
    assert loaded.target_fps == 12
    assert loaded.trigger_seconds == 1.5
    assert loaded.cooldown_seconds == 1.0
    assert loaded.min_detection_confidence == 0.4
    assert loaded.strict_mode is True
    assert loaded.power_mode == "interval"
    assert loaded.eco_fps == 3
    assert loaded.interval_seconds == 45
    assert loaded.posture_reminder_enabled is False
    assert loaded.posture_trigger_seconds == 8.0
    assert loaded.privacy_mode == "dark"
    assert loaded.blur_strength == 45
    assert loaded.show_camera_indicator is False
    assert loaded.auto_hide_fullscreen is False


def test_load_config_handles_corrupt_and_unknown_keys(tmp_path: Path) -> None:
    corrupt_path = tmp_path / "corrupt.json"
    corrupt_path.write_text("{not valid json", encoding="utf-8")
    assert load_config(corrupt_path) == AppConfig()

    extra_path = tmp_path / "extra.json"
    extra_path.write_text('{"trigger_seconds": 2.0, "unknown_key": 123}', encoding="utf-8")
    loaded = load_config(extra_path)
    assert loaded.trigger_seconds == 2.0


def test_load_config_migrates_v1_posture_defaults(tmp_path: Path) -> None:
    v1_path = tmp_path / "v1.json"
    v1_path.write_text(
        '{"posture_max_pitch_deg": 18.0, "posture_trigger_seconds": 5.0}',
        encoding="utf-8",
    )
    migrated = load_config(v1_path)
    assert migrated.config_version == 2
    assert migrated.posture_max_pitch_deg == 10.0
    assert migrated.posture_trigger_seconds == 2.5

    # Ensure migrated defaults persisted to disk and won't reset later user edits.
    saved_again = load_config(v1_path)
    assert saved_again.config_version == 2
    assert saved_again.posture_max_pitch_deg == 10.0
