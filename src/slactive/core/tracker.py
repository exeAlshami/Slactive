"""Hubstaff-style per-second activity rate calculator."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from slactive.config import TrackingConfig


@dataclass(frozen=True)
class WindowResult:
    """Computed activity rate for a completed window or rolling update interval."""

    rate_percent: float
    active_ticks: int
    total_ticks: int
    active_seconds: float
    total_seconds: float
    mode: str


class ActivityTracker:
    """Tracks presence of mouse/keyboard input per tick (Hubstaff-style).

    Each sample tick (default 1.0 second) is recorded as:
      - 1 (Active) if at least one mouse/keyboard event occurred during that tick
      - 0 (Inactive) otherwise

    In 'fixed' mode (exact Hubstaff style):
      Accumulates ticks for `window_minutes` (e.g. 30 min = 1800 ticks), emits
      `active_ticks / total_ticks * 100`, and starts a fresh bucket.

    In 'rolling' mode:
      Maintains a sliding window of the last `window_minutes` ticks and emits
      an updated rate every `update_interval_minutes`.
    """

    def __init__(self, config: TrackingConfig) -> None:
        self._config = config
        self._window_ticks = self._calc_ticks(config.window_minutes, config.sample_interval_seconds)
        self._update_ticks = self._calc_ticks(
            config.update_interval_minutes, config.sample_interval_seconds
        )

        self._fixed_active = 0
        self._fixed_total = 0

        self._rolling_samples: deque[int] = deque(maxlen=self._window_ticks)
        self._rolling_active = 0
        self._rolling_since_update = 0

    @staticmethod
    def _calc_ticks(minutes: float, sample_interval_seconds: float) -> int:
        return max(1, int(round((minutes * 60.0) / sample_interval_seconds)))

    @property
    def window_ticks(self) -> int:
        return self._window_ticks

    @property
    def update_ticks(self) -> int:
        return self._update_ticks

    @property
    def current_rate_percent(self) -> float:
        """Current activity percentage accumulated so far in the active window."""
        if self._config.mode == "fixed":
            if self._fixed_total == 0:
                return 0.0
            return (self._fixed_active / self._fixed_total) * 100.0
        if not self._rolling_samples:
            return 0.0
        return (self._rolling_active / len(self._rolling_samples)) * 100.0

    @property
    def progress_ticks(self) -> tuple[int, int]:
        """Return (elapsed_ticks, target_ticks) until next emission."""
        if self._config.mode == "fixed":
            return (self._fixed_total, self._window_ticks)
        return (self._rolling_since_update, self._update_ticks)

    def reconfigure(self, new_config: TrackingConfig) -> None:
        """Update tracking configuration live while preserving progress where sensible."""
        old = self._config
        self._config = new_config
        new_window_ticks = self._calc_ticks(
            new_config.window_minutes, new_config.sample_interval_seconds
        )
        new_update_ticks = self._calc_ticks(
            new_config.update_interval_minutes, new_config.sample_interval_seconds
        )

        if old.mode != new_config.mode:
            self._fixed_active = 0
            self._fixed_total = 0
            self._rolling_samples = deque(maxlen=new_window_ticks)
            self._rolling_active = 0
            self._rolling_since_update = 0
        elif new_window_ticks != self._window_ticks:
            recent = list(self._rolling_samples)[-new_window_ticks:]
            self._rolling_samples = deque(recent, maxlen=new_window_ticks)
            self._rolling_active = sum(self._rolling_samples)

        self._window_ticks = new_window_ticks
        self._update_ticks = new_update_ticks

    def record_sample(
        self,
        idle_ms: float,
        elapsed_seconds: float | None = None,
    ) -> WindowResult | None:
        """Record one idle-time sample and return a WindowResult if a window completed."""
        sample_sec = self._config.sample_interval_seconds
        sample_ms = sample_sec * 1000.0

        missed_ticks = 0
        if elapsed_seconds is None:
            threshold_ms = sample_ms
        elif elapsed_seconds > sample_sec * 2.0:
            missed_ticks = max(0, int(elapsed_seconds // sample_sec) - 1)
            threshold_ms = sample_ms
        else:
            threshold_ms = max(sample_ms, elapsed_seconds * 1000.0)

        is_active = 1 if idle_ms < threshold_ms else 0

        if self._config.mode == "fixed":
            return self._record_fixed(is_active, missed_ticks)
        return self._record_rolling(is_active, missed_ticks)

    def _record_fixed(self, is_active: int, missed_ticks: int) -> WindowResult | None:
        result: WindowResult | None = None
        sample_sec = self._config.sample_interval_seconds

        if missed_ticks > 0:
            space_left = self._window_ticks - self._fixed_total
            if missed_ticks < space_left:
                self._fixed_total += missed_ticks
            else:
                completed_active = self._fixed_active
                completed_total = self._window_ticks
                remaining_missed = missed_ticks - space_left

                if remaining_missed >= self._window_ticks:
                    result = WindowResult(
                        rate_percent=0.0,
                        active_ticks=0,
                        total_ticks=self._window_ticks,
                        active_seconds=0.0,
                        total_seconds=self._window_ticks * sample_sec,
                        mode="fixed",
                    )
                else:
                    result = WindowResult(
                        rate_percent=(completed_active / completed_total) * 100.0,
                        active_ticks=completed_active,
                        total_ticks=completed_total,
                        active_seconds=completed_active * sample_sec,
                        total_seconds=completed_total * sample_sec,
                        mode="fixed",
                    )

                self._fixed_active = 0
                self._fixed_total = remaining_missed % self._window_ticks

        self._fixed_active += is_active
        self._fixed_total += 1

        if self._fixed_total >= self._window_ticks:
            active = self._fixed_active
            total = self._fixed_total
            result = WindowResult(
                rate_percent=(active / total) * 100.0,
                active_ticks=active,
                total_ticks=total,
                active_seconds=active * sample_sec,
                total_seconds=total * sample_sec,
                mode="fixed",
            )
            self._fixed_active = 0
            self._fixed_total = 0

        return result

    def _record_rolling(self, is_active: int, missed_ticks: int) -> WindowResult | None:
        sample_sec = self._config.sample_interval_seconds

        if missed_ticks >= self._window_ticks:
            self._rolling_samples.clear()
            self._rolling_samples.extend([0] * self._window_ticks)
            self._rolling_active = 0
        elif missed_ticks > 0:
            for _ in range(missed_ticks):
                self._append_rolling(0)

        self._append_rolling(is_active)
        self._rolling_since_update += missed_ticks + 1

        if self._rolling_since_update >= self._update_ticks:
            self._rolling_since_update = 0
            total = len(self._rolling_samples)
            active = self._rolling_active
            return WindowResult(
                rate_percent=(active / total) * 100.0 if total else 0.0,
                active_ticks=active,
                total_ticks=total,
                active_seconds=active * sample_sec,
                total_seconds=total * sample_sec,
                mode="rolling",
            )

        return None

    def _append_rolling(self, value: int) -> None:
        if len(self._rolling_samples) == self._rolling_samples.maxlen:
            oldest = self._rolling_samples[0]
            self._rolling_active -= oldest
        self._rolling_samples.append(value)
        self._rolling_active += value
