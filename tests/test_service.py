"""Tests for core ActivityService and BackgroundService using pure test doubles."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from slactive.config import AppConfig, SlackConfig, StatusRule, TrackingConfig
from slactive.core.lifecycle import BackgroundService
from slactive.core.service import ActivityService


class FakeIdleMonitor:
    name = "fake"

    def __init__(self, samples: list[int]) -> None:
        self._samples = list(samples)
        self._idx = 0
        self.closed = False

    def get_idle_ms(self) -> int:
        val = self._samples[min(self._idx, len(self._samples) - 1)]
        self._idx += 1
        return val

    def close(self) -> None:
        self.closed = True


class FakeConfigSource:
    def __init__(self, config: AppConfig, path: Path = Path("config.yaml")) -> None:
        self._config = config
        self._path = path

    @property
    def path(self) -> Path:
        return self._path

    @property
    def config(self) -> AppConfig:
        return self._config

    def check_reload(self) -> tuple[bool, AppConfig, str | None]:
        return False, self._config, None


class FakeProcessController:
    def __init__(self, pid: int | None = None) -> None:
        self._pid = pid
        self.stopped: list[int] = []
        self.started: list[tuple[Path, bool]] = []

    def running_pid(self) -> int | None:
        return self._pid

    def start_worker(self, config_path: Path, dry_run: bool = False) -> int:
        self.started.append((config_path, dry_run))
        self._pid = 4242
        return self._pid

    def stop_service(self, pid: int) -> None:
        self.stopped.append(pid)
        self._pid = None

    def log_path(self) -> Path:
        return Path("/tmp/slactive/service.log")


def test_activity_service_updates_and_deduplicates_when_no_expiration() -> None:
    cfg = AppConfig(
        slack=SlackConfig(token="xoxp-fake", status_expiration_minutes=0),
        tracking=TrackingConfig(window_minutes=3 / 60, mode="fixed", sample_interval_seconds=1.0),
        rules=(
            StatusRule(min_percent=60, emoji=":fire:", status="Hot ({rate}%)"),
            StatusRule(min_percent=0, emoji=":zzz:", status=""),
        ),
    )
    monitor = FakeIdleMonitor([100, 200, 150, 100, 100, 100, 2000, 3000, 4000])
    updater = MagicMock()
    t = [0.0]

    def fake_monotonic() -> float:
        t[0] += 1.0
        return t[0]

    service = ActivityService(
        config_source=FakeConfigSource(cfg),
        idle_monitor=monitor,
        status_updater=updater,
        dry_run=False,
        monotonic_fn=fake_monotonic,
    )

    for _ in range(9):
        service.tick()

    assert updater.set_status.call_count == 2
    updater.set_status.assert_any_call(emoji=":fire:", text="Hot (100%)", expiration_minutes=0)
    updater.set_status.assert_any_call(emoji=":zzz:", text="", expiration_minutes=0)


def test_activity_service_refreshes_when_expiration_enabled() -> None:
    cfg = AppConfig(
        slack=SlackConfig(token="xoxp-fake", status_expiration_minutes=60),
        tracking=TrackingConfig(window_minutes=2 / 60, mode="fixed", sample_interval_seconds=1.0),
        rules=(StatusRule(min_percent=0, emoji=":fire:", status="Active"),),
    )
    monitor = FakeIdleMonitor([100, 100, 100, 100])
    updater = MagicMock()
    t = [0.0]

    def fake_monotonic() -> float:
        t[0] += 1.0
        return t[0]

    service = ActivityService(
        config_source=FakeConfigSource(cfg),
        idle_monitor=monitor,
        status_updater=updater,
        monotonic_fn=fake_monotonic,
    )

    for _ in range(4):
        service.tick()

    assert updater.set_status.call_count == 2


def test_background_service_lifecycle() -> None:
    procs = FakeProcessController(pid=None)
    bg = BackgroundService(procs)

    assert "stopped" in bg.status().lower()
    assert "already stopped" in bg.stop().lower()

    msg = bg.start(Path("/tmp/config.yaml"), dry_run=True)
    assert "4242" in msg
    assert "[dry-run]" in msg
    assert "running" in bg.status().lower()

    # Starting again replaces previous worker
    bg.start(Path("/tmp/config.yaml"))
    assert procs.stopped == [4242]

    stop_msg = bg.stop()
    assert stop_msg == "Slactive stopped."
    assert procs.stopped == [4242, 4242]
