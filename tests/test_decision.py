"""Unit tests for ThreatStateMachine hysteresis, grace window, and reset."""

from kove_guard.decision import GuardState, ThreatStateMachine


def test_safe_when_no_secondary_looking() -> None:
    sm = ThreatStateMachine(trigger_seconds=1.0, cooldown_seconds=0.8, grace_miss_seconds=0.25)
    for ts in [0.0, 0.5, 1.5, 3.0]:
        snap = sm.update(secondary_looking=False, now=ts, face_count=1)
        assert snap.state == GuardState.SAFE
        assert snap.blur_active is False
        assert snap.gaze_duration == 0.0


def test_passerby_under_one_second_never_blurs() -> None:
    sm = ThreatStateMachine(trigger_seconds=1.0, cooldown_seconds=0.8, grace_miss_seconds=0.25)

    snap1 = sm.update(secondary_looking=True, now=10.0, face_count=2, threat_side="left")
    assert snap1.state == GuardState.WARNING
    assert snap1.blur_active is False

    snap2 = sm.update(secondary_looking=True, now=10.8, face_count=2, threat_side="left")
    assert snap2.state == GuardState.WARNING
    assert snap2.blur_active is False
    assert 0.79 <= snap2.trigger_progress <= 0.81

    # Leaves before 1.0s and stays away past grace window.
    snap3 = sm.update(secondary_looking=False, now=11.1, face_count=1)
    assert snap3.state == GuardState.SAFE
    assert snap3.blur_active is False


def test_peeker_over_one_second_triggers_blur_and_cooldown() -> None:
    sm = ThreatStateMachine(trigger_seconds=1.0, cooldown_seconds=0.8, grace_miss_seconds=0.25)

    sm.update(secondary_looking=True, now=1.0, face_count=2, threat_side="right")
    snap_warn = sm.update(secondary_looking=True, now=1.6, face_count=2, threat_side="right")
    assert snap_warn.state == GuardState.WARNING
    assert snap_warn.blur_active is False

    snap_threat = sm.update(secondary_looking=True, now=2.05, face_count=2, threat_side="right")
    assert snap_threat.state == GuardState.THREAT
    assert snap_threat.blur_active is True
    assert snap_threat.threat_side == "right"

    # Peeker stops looking, but cooldown (0.8s) keeps blur active until 2.85s.
    snap_cooldown = sm.update(secondary_looking=False, now=2.5, face_count=1)
    assert snap_cooldown.state == GuardState.THREAT
    assert snap_cooldown.blur_active is True

    snap_clear = sm.update(secondary_looking=False, now=2.9, face_count=1)
    assert snap_clear.state == GuardState.SAFE
    assert snap_clear.blur_active is False
    assert snap_clear.threat_side is None


def test_grace_miss_preserves_timer_during_brief_blink() -> None:
    sm = ThreatStateMachine(trigger_seconds=1.0, cooldown_seconds=0.8, grace_miss_seconds=0.25)

    sm.update(secondary_looking=True, now=0.0, face_count=2, threat_side="left")
    sm.update(secondary_looking=True, now=0.7, face_count=2, threat_side="left")
    # Brief 0.15s drop within grace window keeps WARNING state and start timestamp.
    snap_grace = sm.update(secondary_looking=False, now=0.85, face_count=2)
    assert snap_grace.state == GuardState.WARNING
    assert snap_grace.blur_active is False

    # Resuming gaze at 1.05s reaches > 1.0s since t=0.0.
    snap_threat = sm.update(secondary_looking=True, now=1.05, face_count=2, threat_side="left")
    assert snap_threat.state == GuardState.THREAT
    assert snap_threat.blur_active is True


def test_reset_clears_blur_immediately() -> None:
    sm = ThreatStateMachine(trigger_seconds=1.0, cooldown_seconds=0.8)
    sm.update(secondary_looking=True, now=0.0, face_count=2, threat_side="center")
    snap = sm.update(secondary_looking=True, now=1.2, face_count=2, threat_side="center")
    assert snap.blur_active is True

    sm.reset()
    snap_after = sm.update(secondary_looking=False, now=1.3, face_count=1)
    assert snap_after.state == GuardState.SAFE
    assert snap_after.blur_active is False
