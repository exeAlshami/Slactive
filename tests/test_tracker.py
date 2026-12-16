"""Tests for Hubstaff-style per-second activity calculation."""

from __future__ import annotations

import pytest

from slactive.config import TrackingConfig
from slactive.core.tracker import ActivityTracker


def test_fixed_mode_exact_hubstaff_math() -> None:
    tracker = ActivityTracker(
        TrackingConfig(window_minutes=10 / 60, mode="fixed", sample_interval_seconds=1.0)
    )
    assert tracker.window_ticks == 10

    samples = [200, 1500, 500, 2000, 3000, 999, 1000, 2500, 4000, 5000]
    results = [tracker.record_sample(ms, elapsed_seconds=1.0) for ms in samples]

    assert all(r is None for r in results[:-1])
    final = results[-1]
    assert final is not None
    assert final.active_ticks == 3
    assert final.total_ticks == 10
    assert final.rate_percent == pytest.approx(30.0)
    assert tracker.progress_ticks == (0, 10)


def test_fixed_mode_jitter_tolerance() -> None:
    tracker = ActivityTracker(
        TrackingConfig(window_minutes=2 / 60, mode="fixed", sample_interval_seconds=1.0)
    )
    assert tracker.record_sample(1010, elapsed_seconds=1.03) is None
    res = tracker.record_sample(1200, elapsed_seconds=1.02)
    assert res is not None
    assert res.active_ticks == 1
    assert res.rate_percent == pytest.approx(50.0)


def test_fixed_mode_handles_suspend_gap() -> None:
    tracker = ActivityTracker(
        TrackingConfig(window_minutes=10 / 60, mode="fixed", sample_interval_seconds=1.0)
    )
    for _ in range(4):
        assert tracker.record_sample(100, elapsed_seconds=1.0) is None

    res = tracker.record_sample(100, elapsed_seconds=8.0)
    assert res is not None
    assert res.active_ticks == 4
    assert res.total_ticks == 10
    assert res.rate_percent == pytest.approx(40.0)
    assert tracker.progress_ticks == (2, 10)


def test_fixed_mode_handles_long_overnight_sleep() -> None:
    tracker = ActivityTracker(
        TrackingConfig(window_minutes=10 / 60, mode="fixed", sample_interval_seconds=1.0)
    )
    for _ in range(5):
        tracker.record_sample(100, elapsed_seconds=1.0)

    res = tracker.record_sample(2000, elapsed_seconds=3600.0)
    assert res is not None
    assert res.rate_percent == pytest.approx(0.0)


def test_rolling_mode_sliding_window() -> None:
    tracker = ActivityTracker(
        TrackingConfig(
            window_minutes=4 / 60,
            mode="rolling",
            update_interval_minutes=2 / 60,
            sample_interval_seconds=1.0,
        )
    )
    assert tracker.record_sample(100, 1.0) is None
    r1 = tracker.record_sample(100, 1.0)
    assert r1 is not None and r1.rate_percent == pytest.approx(100.0)

    assert tracker.record_sample(2000, 1.0) is None
    r2 = tracker.record_sample(3000, 1.0)
    assert r2 is not None and r2.rate_percent == pytest.approx(50.0)

    assert tracker.record_sample(4000, 1.0) is None
    r3 = tracker.record_sample(5000, 1.0)
    assert r3 is not None and r3.rate_percent == pytest.approx(0.0)


def test_reconfigure_preserves_rolling_samples() -> None:
    tracker = ActivityTracker(
        TrackingConfig(
            window_minutes=6 / 60,
            mode="rolling",
            update_interval_minutes=2 / 60,
            sample_interval_seconds=1.0,
        )
    )
    for ms in [100, 100, 2000, 100]:
        tracker.record_sample(ms, 1.0)
    tracker.reconfigure(
        TrackingConfig(
            window_minutes=2 / 60,
            mode="rolling",
            update_interval_minutes=2 / 60,
            sample_interval_seconds=1.0,
        )
    )
    assert tracker.current_rate_percent == pytest.approx(50.0)
