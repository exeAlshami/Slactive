"""Core activity monitoring orchestration (pure application service)."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from slactive.config import AppConfig
from slactive.core.ports import (
    ConfigSource,
    IdleMonitor,
    IdleReadError,
    StatusUpdateError,
    StatusUpdater,
)
from slactive.core.tracker import ActivityTracker, WindowResult

logger = logging.getLogger(__name__)


class ActivityService:
    """Samples activity via IdleMonitor and dispatches matched rules to StatusUpdater."""

    def __init__(
        self,
        config_source: ConfigSource,
        idle_monitor: IdleMonitor,
        status_updater: StatusUpdater,
        dry_run: bool = False,
        monotonic_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self._config_source = config_source
        self._monitor = idle_monitor
        self._updater = status_updater
        self._dry_run = dry_run
        self._monotonic = monotonic_fn
        self._stop_event = threading.Event()

        self._tracker = ActivityTracker(config_source.config.tracking)
        self._last_sent_status: tuple[str, str] | None = None
        self._last_reload_check = self._monotonic()
        self._last_tick_time: float | None = None

    @property
    def tracker(self) -> ActivityTracker:
        return self._tracker

    def stop(self) -> None:
        """Signal the sampling loop to exit cleanly."""
        self._stop_event.set()

    def close(self) -> None:
        """Release underlying monitor resources."""
        self.stop()
        self._monitor.close()

    def _maybe_reload_config(self, now: float) -> AppConfig:
        cfg = self._config_source.config
        if now - self._last_reload_check < cfg.tracking.config_reload_seconds:
            return cfg

        self._last_reload_check = now
        reloaded, new_cfg, error = self._config_source.check_reload()
        if error:
            logger.error("Config reload failed (keeping previous config): %s", error)
            return cfg

        if reloaded:
            logger.info(
                "Reloaded config from %s (mode=%s, window=%.1fm, rules=%d)",
                self._config_source.path,
                new_cfg.tracking.mode,
                new_cfg.tracking.window_minutes,
                len(new_cfg.rules),
            )
            self._tracker.reconfigure(new_cfg.tracking)
            self._updater.update_token(new_cfg.slack.token)
            self._last_sent_status = None
        return new_cfg

    def _apply_window_result(self, result: WindowResult, cfg: AppConfig) -> None:
        rule = cfg.match_rule(result.rate_percent)
        if rule is None:
            logger.info(
                "Window complete: %.1f%% (%d/%d active) — no matching rule; status unchanged.",
                result.rate_percent,
                result.active_ticks,
                result.total_ticks,
            )
            return

        emoji = rule.emoji
        status_text = rule.render_status(result.rate_percent)
        expiration_minutes = cfg.slack.status_expiration_minutes

        logger.info(
            "Window complete: %.1f%% (%d/%d active) -> emoji=%r status=%r (expire=%dm)",
            result.rate_percent,
            result.active_ticks,
            result.total_ticks,
            emoji,
            status_text,
            expiration_minutes,
        )

        # Skip redundant calls only when expiration is disabled and status did not change.
        if expiration_minutes == 0 and self._last_sent_status == (emoji, status_text):
            logger.debug("Status unchanged and no expiration set; skipping update.")
            return

        if self._dry_run:
            logger.info(
                "[DRY RUN] Would update Slack status -> emoji=%r status=%r expiration=%dm",
                emoji,
                status_text,
                expiration_minutes,
            )
            self._last_sent_status = (emoji, status_text)
            return

        try:
            self._updater.set_status(
                emoji=emoji,
                text=status_text,
                expiration_minutes=expiration_minutes,
            )
            self._last_sent_status = (emoji, status_text)
            logger.info("Slack status updated successfully.")
        except StatusUpdateError as exc:
            logger.error("Failed to update Slack status: %s", exc)

    def tick(self) -> WindowResult | None:
        """Execute a single sampling tick."""
        now = self._monotonic()
        cfg = self._maybe_reload_config(now)

        elapsed: float | None = None
        if self._last_tick_time is not None:
            elapsed = max(0.0, now - self._last_tick_time)
        self._last_tick_time = now

        try:
            idle_ms = self._monitor.get_idle_ms()
        except IdleReadError as exc:
            logger.error("Idle monitor read failed: %s", exc)
            return None

        result = self._tracker.record_sample(idle_ms=idle_ms, elapsed_seconds=elapsed)
        if result is not None:
            self._apply_window_result(result, cfg)
        return result

    def run(self, ready: Callable[[], None] | None = None) -> None:
        """Run the continuous drift-free tracking loop until stopped."""
        cfg = self._config_source.config
        logger.info(
            "Starting Slactive (backend=%s, mode=%s, window=%.1fm, sample=%.1fs, dry_run=%s)",
            self._monitor.name,
            cfg.tracking.mode,
            cfg.tracking.window_minutes,
            cfg.tracking.sample_interval_seconds,
            self._dry_run,
        )
        if cfg.tracking.mode == "rolling":
            logger.info(
                "Rolling mode enabled: updating Slack every %.1f minutes.",
                cfg.tracking.update_interval_minutes,
            )
        for warning in cfg.coverage_warnings():
            logger.warning("Config warning: %s", warning)

        if ready is not None:
            ready()

        next_tick = self._monotonic()
        while not self._stop_event.is_set():
            self.tick()
            interval = self._config_source.config.tracking.sample_interval_seconds
            next_tick += interval
            now = self._monotonic()
            if next_tick < now - interval:
                next_tick = now + interval
            sleep_for = max(0.0, next_tick - now)
            if self._stop_event.wait(timeout=sleep_for):
                break

        logger.info("Slactive stopped.")
