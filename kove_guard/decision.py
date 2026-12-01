"""Threat duration and hysteresis state machine for shoulder-surfing detection."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class GuardState(str, Enum):
    """High-level monitoring state reported to the UI."""

    DISABLED = "DISABLED"
    PAUSED = "PAUSED"
    SAFE = "SAFE"
    WARNING = "WARNING"
    THREAT = "THREAT"


@dataclass(frozen=True)
class DecisionSnapshot:
    """Result of evaluating one frame's gaze state at a point in time."""

    state: GuardState
    blur_active: bool
    gaze_duration: float
    trigger_progress: float
    threat_side: str | None
    face_count: int


class ThreatStateMachine:
    """Tracks continuous peeker gaze duration with grace and cooldown hysteresis."""

    def __init__(
        self,
        trigger_seconds: float = 1.0,
        cooldown_seconds: float = 0.8,
        grace_miss_seconds: float = 0.25,
    ) -> None:
        self.trigger_seconds = max(0.1, float(trigger_seconds))
        self.cooldown_seconds = max(0.0, float(cooldown_seconds))
        self.grace_miss_seconds = max(0.0, float(grace_miss_seconds))

        self._gaze_start_ts: float | None = None
        self._last_looking_ts: float | None = None
        self._blur_active: bool = False
        self._last_threat_side: str | None = None

    def update_params(
        self,
        trigger_seconds: float,
        cooldown_seconds: float,
        grace_miss_seconds: float,
    ) -> None:
        """Update timing thresholds without disrupting active state unnecessarily."""
        self.trigger_seconds = max(0.1, float(trigger_seconds))
        self.cooldown_seconds = max(0.0, float(cooldown_seconds))
        self.grace_miss_seconds = max(0.0, float(grace_miss_seconds))

    def reset(self) -> None:
        """Clear active timers and deactivate privacy blur immediately."""
        self._gaze_start_ts = None
        self._last_looking_ts = None
        self._blur_active = False
        self._last_threat_side = None

    def update(
        self,
        secondary_looking: bool,
        now: float,
        face_count: int = 0,
        threat_side: str | None = None,
    ) -> DecisionSnapshot:
        """Advance state machine given whether a secondary face is looking at the screen."""
        if secondary_looking:
            self._last_looking_ts = now
            if threat_side is not None:
                self._last_threat_side = threat_side
            if self._gaze_start_ts is None:
                self._gaze_start_ts = now

            gaze_duration = max(0.0, now - self._gaze_start_ts)
            progress = min(1.0, gaze_duration / self.trigger_seconds)
            if gaze_duration >= self.trigger_seconds:
                self._blur_active = True
                return DecisionSnapshot(
                    state=GuardState.THREAT,
                    blur_active=True,
                    gaze_duration=gaze_duration,
                    trigger_progress=1.0,
                    threat_side=self._last_threat_side,
                    face_count=face_count,
                )

            return DecisionSnapshot(
                state=GuardState.WARNING,
                blur_active=self._blur_active,
                gaze_duration=gaze_duration,
                trigger_progress=progress,
                threat_side=self._last_threat_side,
                face_count=face_count,
            )

        # No secondary face is currently looking at the screen.
        if self._blur_active:
            elapsed_since_last = (
                float("inf") if self._last_looking_ts is None else max(0.0, now - self._last_looking_ts)
            )
            if elapsed_since_last < self.cooldown_seconds:
                gaze_duration = (
                    0.0 if self._gaze_start_ts is None else max(0.0, now - self._gaze_start_ts)
                )
                return DecisionSnapshot(
                    state=GuardState.THREAT,
                    blur_active=True,
                    gaze_duration=gaze_duration,
                    trigger_progress=1.0,
                    threat_side=self._last_threat_side,
                    face_count=face_count,
                )

            self.reset()
            return DecisionSnapshot(
                state=GuardState.SAFE,
                blur_active=False,
                gaze_duration=0.0,
                trigger_progress=0.0,
                threat_side=None,
                face_count=face_count,
            )

        if self._gaze_start_ts is not None and self._last_looking_ts is not None:
            miss_elapsed = max(0.0, now - self._last_looking_ts)
            if miss_elapsed <= self.grace_miss_seconds:
                gaze_duration = max(0.0, self._last_looking_ts - self._gaze_start_ts)
                return DecisionSnapshot(
                    state=GuardState.WARNING,
                    blur_active=False,
                    gaze_duration=gaze_duration,
                    trigger_progress=min(1.0, gaze_duration / self.trigger_seconds),
                    threat_side=self._last_threat_side,
                    face_count=face_count,
                )

        self._gaze_start_ts = None
        self._last_looking_ts = None
        self._last_threat_side = None
        return DecisionSnapshot(
            state=GuardState.SAFE,
            blur_active=False,
            gaze_duration=0.0,
            trigger_progress=0.0,
            threat_side=None,
            face_count=face_count,
        )
