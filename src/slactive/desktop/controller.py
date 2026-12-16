"""Settings actions, independent of Tk widgets and concrete OS adapters."""

from __future__ import annotations

import shlex
from collections.abc import Callable
from pathlib import Path
from typing import Any

from slactive.config import AppConfig, ConfigError, SlackConfig, StatusRule, TrackingConfig


class SettingsController:
    def __init__(
        self,
        *,
        load: Callable[[], AppConfig],
        save: Callable[[AppConfig], Path],
        start: Callable[[Path], str],
        stop: Callable[[], str],
        status: Callable[[], str],
        test_auth: Callable[[str], dict[str, Any]],
        launcher: Callable[[], list[str]],
        config_path: Callable[[], Path],
    ) -> None:
        self._load = load
        self._save = save
        self._start = start
        self._stop = stop
        self._status = status
        self._test_auth = test_auth
        self._launcher = launcher
        self._config_path = config_path

    def load(self) -> tuple[AppConfig, str]:
        try:
            config = self._load()
            return config, self._status()
        except (ConfigError, OSError, ValueError) as exc:
            return AppConfig(), f"Using defaults ({exc})"

    def read_config(
        self,
        tracking_values: dict[str, Any],
        slack_values: dict[str, Any],
        rule_rows: list[dict[str, Any]],
    ) -> AppConfig:
        try:
            window_minutes = _parse_float(tracking_values["window_minutes"], "Window (minutes)")
            update_interval = _parse_float(
                tracking_values["update_interval_minutes"], "Rolling update (minutes)"
            )
            sample_interval = _parse_float(
                tracking_values["sample_interval_seconds"], "Sample interval (seconds)"
            )
            reload_seconds = _parse_float(
                tracking_values.get("config_reload_seconds", 5.0), "Config reload (seconds)"
            )
            mode = str(tracking_values["mode"]).strip().lower()
            tracking = TrackingConfig(
                window_minutes=window_minutes,
                mode=mode,
                update_interval_minutes=update_interval,
                sample_interval_seconds=sample_interval,
                config_reload_seconds=reload_seconds,
            )

            exp_minutes = int(_parse_float(slack_values["status_expiration_minutes"], "Auto-expire"))
            slack = SlackConfig(
                token=str(slack_values.get("token", "")).strip(),
                status_expiration_minutes=exp_minutes,
            )

            if not rule_rows:
                raise ConfigError("Add at least one activity percentage rule.")

            parsed_rules: list[StatusRule] = []
            for idx, row in enumerate(rule_rows, start=1):
                min_p = _parse_float(row["min_percent"], f"Rule #{idx} Min %")
                raw_max = str(row.get("max_percent", "") or "").strip()
                max_p = _parse_float(raw_max, f"Rule #{idx} Max %") if raw_max else None
                parsed_rules.append(
                    StatusRule(
                        min_percent=min_p,
                        max_percent=max_p,
                        emoji=str(row.get("emoji", "")),
                        status=str(row.get("status", "")),
                    )
                )

            return AppConfig(slack=slack, tracking=tracking, rules=tuple(parsed_rules))
        except ConfigError as exc:
            raise ValueError(str(exc)) from exc

    def save(self, config: AppConfig) -> str:
        saved_path = self._save(config)
        return f"Settings saved to {saved_path.name}. Running workers auto-reload."

    def start(self, config: AppConfig) -> str:
        saved_path = self._save(config)
        return f"Settings saved. {self._start(saved_path)}"

    def stop(self) -> str:
        return self._stop()

    def status(self) -> str:
        return self._status()

    def test_slack(self, token: str) -> str:
        auth = self._test_auth(token)
        team = auth.get("team", "workspace")
        user = auth.get("user", "user")
        return f"Slack OK — {user} @ {team}."

    def command(self, config: AppConfig) -> str:
        saved_path = self._save(config)
        return shlex.join([*self._launcher(), "start", "--config", str(saved_path)])

    def config_path(self) -> Path:
        return self._config_path()


def _parse_float(raw: Any, label: str) -> float:
    try:
        return float(str(raw).strip())
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"Enter a valid number for {label}.") from exc
