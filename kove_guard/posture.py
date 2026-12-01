"""Posture reminder state machine for detecting sustained downward head tilt."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PostureSnapshot:
    """Result of evaluating the primary user's head tilt over time."""

    is_slouching: bool
    slouch_duration: float
    reminder_active: bool
    should_notify: bool
    owner_pitch_deg: float


class PostureMonitor:
    """Tracks continuous looking-down duration with brief blink/drop grace."""

    def __init__(
        self,
        max_pitch_deg: float = 10.0,
        trigger_seconds: float = 2.5,
        notify_cooldown_seconds: float = 30.0,
        grace_miss_seconds: float = 2.0,
        upright_clear_seconds: float = 1.2,
        deep_bow_max_occlusion_seconds: float = 6.0,
    ) -> None:
        self.max_pitch_deg = max(5.0, float(max_pitch_deg))
        self.trigger_seconds = max(1.0, float(trigger_seconds))
        self.notify_cooldown_seconds = max(5.0, float(notify_cooldown_seconds))
        self.grace_miss_seconds = max(0.0, float(grace_miss_seconds))
        self.upright_clear_seconds = max(0.2, float(upright_clear_seconds))
        self.deep_bow_max_occlusion_seconds = max(0.5, float(deep_bow_max_occlusion_seconds))

        self._slouch_start_ts: float | None = None
        self._last_slouch_ts: float | None = None
        self._reminder_active: bool = False
        self._last_notify_ts: float | None = None
        self._last_pitch_deg: float = 0.0
        self._baseline_pitch: float | None = None
        self._baseline_center_y: float | None = None
        self._baseline_samples: int = 0

    def update_params(
        self,
        max_pitch_deg: float,
        trigger_seconds: float,
        notify_cooldown_seconds: float,
    ) -> None:
        self.max_pitch_deg = max(5.0, float(max_pitch_deg))
        self.trigger_seconds = max(1.0, float(trigger_seconds))
        self.notify_cooldown_seconds = max(5.0, float(notify_cooldown_seconds))

    def _clear_slouch_state(self) -> None:
        self._slouch_start_ts = None
        self._last_slouch_ts = None
        self._reminder_active = False

    def reset(self) -> None:
        self._clear_slouch_state()
        self._last_pitch_deg = 0.0
        self._baseline_pitch = None
        self._baseline_center_y = None
        self._baseline_samples = 0

    def update(
        self,
        has_owner: bool,
        owner_pitch_deg: float,
        owner_center_y: float,
        now: float,
    ) -> PostureSnapshot:
        """Advance posture monitor given the primary user's current pitch & vertical position."""
        if not has_owner:
            if self._slouch_start_ts is not None and self._last_slouch_ts is not None:
                missing_for = max(0.0, now - self._last_slouch_ts)
                if missing_for <= self.deep_bow_max_occlusion_seconds:
                    duration = max(0.0, now - self._slouch_start_ts)
                    should_notify = False
                    if duration >= self.trigger_seconds:
                        self._reminder_active = True
                        if (
                            self._last_notify_ts is None
                            or (now - self._last_notify_ts) >= self.notify_cooldown_seconds
                        ):
                            self._last_notify_ts = now
                            should_notify = True
                    return PostureSnapshot(
                        is_slouching=True,
                        slouch_duration=duration,
                        reminder_active=self._reminder_active,
                        should_notify=should_notify,
                        owner_pitch_deg=self._last_pitch_deg,
                    )
            self._clear_slouch_state()
            return PostureSnapshot(
                is_slouching=False,
                slouch_duration=0.0,
                reminder_active=False,
                should_notify=False,
                owner_pitch_deg=0.0,
            )

        self._last_pitch_deg = owner_pitch_deg
        has_baseline = (
            self._baseline_samples >= 3
            and self._baseline_pitch is not None
            and self._baseline_center_y is not None
        )
        rel_pitch_trigger = max(5.5, self.max_pitch_deg * 0.70)

        is_slouching = (
            owner_pitch_deg >= self.max_pitch_deg
            or (owner_center_y >= 0.62 and owner_pitch_deg >= self.max_pitch_deg * 0.45)
            or owner_center_y >= 0.70
            or (
                has_baseline
                and (owner_pitch_deg - self._baseline_pitch) >= rel_pitch_trigger
                and owner_pitch_deg >= 2.0
            )
            or (
                has_baseline
                and (owner_center_y - self._baseline_center_y) >= 0.13
                and owner_center_y >= 0.56
            )
        )

        if (
            not is_slouching
            and owner_pitch_deg < self.max_pitch_deg * 0.75
            and owner_center_y < 0.62
        ):
            clamped_pitch = min(5.0, owner_pitch_deg)
            clamped_y = min(0.55, owner_center_y)
            if self._baseline_pitch is None or self._baseline_center_y is None:
                self._baseline_pitch = clamped_pitch
                self._baseline_center_y = clamped_y
                self._baseline_samples = 1
            else:
                alpha = 0.20 if self._baseline_samples < 5 else 0.03
                self._baseline_pitch = min(
                    5.0,
                    (1.0 - alpha) * self._baseline_pitch + alpha * clamped_pitch,
                )
                self._baseline_center_y = min(
                    0.55,
                    (1.0 - alpha) * self._baseline_center_y + alpha * clamped_y,
                )
                self._baseline_samples += 1

        if is_slouching:
            self._last_slouch_ts = now
            if self._slouch_start_ts is None:
                self._slouch_start_ts = now

            duration = max(0.0, now - self._slouch_start_ts)
            should_notify = False
            if duration >= self.trigger_seconds:
                self._reminder_active = True
                if (
                    self._last_notify_ts is None
                    or (now - self._last_notify_ts) >= self.notify_cooldown_seconds
                ):
                    self._last_notify_ts = now
                    should_notify = True

            return PostureSnapshot(
                is_slouching=True,
                slouch_duration=duration,
                reminder_active=self._reminder_active,
                should_notify=should_notify,
                owner_pitch_deg=owner_pitch_deg,
            )

        # User is upright or looking up.
        if self._reminder_active:
            elapsed = (
                float("inf") if self._last_slouch_ts is None else max(0.0, now - self._last_slouch_ts)
            )
            if elapsed < self.upright_clear_seconds:
                duration = 0.0 if self._slouch_start_ts is None else max(0.0, now - self._slouch_start_ts)
                return PostureSnapshot(
                    is_slouching=False,
                    slouch_duration=duration,
                    reminder_active=True,
                    should_notify=False,
                    owner_pitch_deg=owner_pitch_deg,
                )
            self._clear_slouch_state()
            return PostureSnapshot(
                is_slouching=False,
                slouch_duration=0.0,
                reminder_active=False,
                should_notify=False,
                owner_pitch_deg=owner_pitch_deg,
            )

        if self._slouch_start_ts is not None and self._last_slouch_ts is not None:
            if (now - self._last_slouch_ts) <= self.grace_miss_seconds:
                duration = max(0.0, self._last_slouch_ts - self._slouch_start_ts)
                return PostureSnapshot(
                    is_slouching=False,
                    slouch_duration=duration,
                    reminder_active=False,
                    should_notify=False,
                    owner_pitch_deg=owner_pitch_deg,
                )

        self._slouch_start_ts = None
        self._last_slouch_ts = None
        return PostureSnapshot(
            is_slouching=False,
            slouch_duration=0.0,
            reminder_active=False,
            should_notify=False,
            owner_pitch_deg=owner_pitch_deg,
        )
