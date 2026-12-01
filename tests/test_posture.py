"""Unit tests for PostureMonitor slouch detection and notification rate-limiting."""

from kove_guard.posture import PostureMonitor


def test_upright_never_triggers_reminder() -> None:
    pm = PostureMonitor(max_pitch_deg=18.0, trigger_seconds=5.0, notify_cooldown_seconds=30.0)
    for ts in (0.0, 2.0, 6.0, 12.0):
        snap = pm.update(has_owner=True, owner_pitch_deg=4.0, owner_center_y=0.45, now=ts)
        assert snap.is_slouching is False
        assert snap.reminder_active is False
        assert snap.should_notify is False


def test_brief_look_down_under_trigger_does_not_remind() -> None:
    pm = PostureMonitor(max_pitch_deg=18.0, trigger_seconds=5.0)
    pm.update(has_owner=True, owner_pitch_deg=24.0, owner_center_y=0.55, now=0.0)
    snap = pm.update(has_owner=True, owner_pitch_deg=24.0, owner_center_y=0.55, now=3.5)
    assert snap.is_slouching is True
    assert snap.reminder_active is False
    assert snap.should_notify is False

    # User sits upright again.
    snap_up = pm.update(has_owner=True, owner_pitch_deg=2.0, owner_center_y=0.45, now=4.5)
    assert snap_up.reminder_active is False


def test_sustained_slouch_triggers_and_rate_limits_notifications() -> None:
    pm = PostureMonitor(
        max_pitch_deg=18.0,
        trigger_seconds=5.0,
        notify_cooldown_seconds=30.0,
        upright_clear_seconds=1.5,
    )
    pm.update(has_owner=True, owner_pitch_deg=25.0, owner_center_y=0.55, now=0.0)
    snap_5s = pm.update(has_owner=True, owner_pitch_deg=25.0, owner_center_y=0.55, now=5.1)
    assert snap_5s.reminder_active is True
    assert snap_5s.should_notify is True

    # Within 30s cooldown, reminder stays active on UI without spamming tray notifications.
    snap_15s = pm.update(has_owner=True, owner_pitch_deg=25.0, owner_center_y=0.55, now=15.0)
    assert snap_15s.reminder_active is True
    assert snap_15s.should_notify is False

    # Past 30s cooldown, next notification fires once.
    snap_36s = pm.update(has_owner=True, owner_pitch_deg=25.0, owner_center_y=0.55, now=36.0)
    assert snap_36s.reminder_active is True
    assert snap_36s.should_notify is True

    # Upright past clear window clears reminder cleanly.
    pm.update(has_owner=True, owner_pitch_deg=3.0, owner_center_y=0.45, now=36.5)
    snap_clear = pm.update(has_owner=True, owner_pitch_deg=3.0, owner_center_y=0.45, now=38.2)
    assert snap_clear.reminder_active is False


def test_default_calibration_and_low_frame_slouch_detection() -> None:
    pm = PostureMonitor()
    assert pm.max_pitch_deg == 10.0
    assert pm.trigger_seconds == 2.5

    # Moderate slouching (5.0 deg) combined with lowered head in frame (>= 0.62)
    pm.update(has_owner=True, owner_pitch_deg=5.0, owner_center_y=0.63, now=0.0)
    snap = pm.update(has_owner=True, owner_pitch_deg=5.0, owner_center_y=0.63, now=2.6)
    assert snap.is_slouching is True
    assert snap.reminder_active is True

    # Pitch >= 10.0 triggers even at normal vertical center
    pm2 = PostureMonitor()
    pm2.update(has_owner=True, owner_pitch_deg=10.5, owner_center_y=0.50, now=0.0)
    snap2 = pm2.update(has_owner=True, owner_pitch_deg=10.5, owner_center_y=0.50, now=2.6)
    assert snap2.is_slouching is True
    assert snap2.reminder_active is True


def test_upward_tilted_camera_relative_pitch_triggers_reminder() -> None:
    pm = PostureMonitor()
    # Learn upright baseline around -8.0 deg (laptop webcam angled upward)
    for t in (0.0, 0.5, 1.0, 1.5):
        snap = pm.update(has_owner=True, owner_pitch_deg=-8.0, owner_center_y=0.45, now=t)
        assert snap.is_slouching is False

    # User bows down to +3.0 deg (+11 deg relative shift >= 7.0 deg and >= 2.0 deg)
    pm.update(has_owner=True, owner_pitch_deg=3.0, owner_center_y=0.50, now=2.0)
    snap = pm.update(has_owner=True, owner_pitch_deg=3.0, owner_center_y=0.50, now=4.6)
    assert snap.is_slouching is True
    assert snap.reminder_active is True


def test_forward_slouch_low_center_y_triggers_reminder() -> None:
    pm = PostureMonitor()
    for t in (0.0, 0.5, 1.0):
        pm.update(has_owner=True, owner_pitch_deg=0.0, owner_center_y=0.45, now=t)

    # Head drops down in frame to center_y=0.62 (+0.17 >= 0.13 and >= 0.56)
    pm.update(has_owner=True, owner_pitch_deg=0.0, owner_center_y=0.62, now=2.0)
    snap = pm.update(has_owner=True, owner_pitch_deg=0.0, owner_center_y=0.62, now=4.6)
    assert snap.is_slouching is True
    assert snap.reminder_active is True

    # Absolute low center_y >= 0.70 triggers even without baseline
    pm2 = PostureMonitor()
    pm2.update(has_owner=True, owner_pitch_deg=0.0, owner_center_y=0.71, now=0.0)
    snap2 = pm2.update(has_owner=True, owner_pitch_deg=0.0, owner_center_y=0.71, now=2.6)
    assert snap2.is_slouching is True
    assert snap2.reminder_active is True


def test_deep_bow_occlusion_continues_and_clears_after_max_timeout() -> None:
    pm = PostureMonitor(
        max_pitch_deg=10.0,
        trigger_seconds=2.5,
        deep_bow_max_occlusion_seconds=6.0,
    )
    pm.update(has_owner=True, owner_pitch_deg=11.0, owner_center_y=0.55, now=0.0)
    # Steep downward bow causes YuNet to lose face detection
    snap_occluded = pm.update(has_owner=False, owner_pitch_deg=0.0, owner_center_y=0.0, now=2.7)
    assert snap_occluded.is_slouching is True
    assert snap_occluded.reminder_active is True

    # Gone > 6.0s -> stepped away, clears slouch timer & reminder
    snap_away = pm.update(has_owner=False, owner_pitch_deg=0.0, owner_center_y=0.0, now=7.0)
    assert snap_away.is_slouching is False
    assert snap_away.reminder_active is False
