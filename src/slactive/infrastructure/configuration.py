"""Persist user UI preferences outside the application core."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from platformdirs import user_config_path

from slactive.config import AppConfig, ConfigError


def settings_path() -> Path:
    """Return the internal app-managed UI settings store (~/.config/slactive/settings.json)."""
    return user_config_path("slactive", appauthor=False) / "settings.json"


def load_config() -> AppConfig:
    """Load saved UI settings, falling back to defaults if not configured yet."""
    path = settings_path()
    if not path.exists():
        env_token = os.environ.get("SLACK_USER_TOKEN", "").strip()
        return AppConfig.from_dict(
            {
                "slack": {"token": env_token, "status_expiration_minutes": 60},
                "tracking": {},
                "rules": [
                    {"min_percent": 70, "emoji": ":fire:", "status": "Deep work ({rate}%)"},
                    {"min_percent": 40, "emoji": ":computer:", "status": "Active ({rate}%)"},
                    {"min_percent": 15, "emoji": ":coffee:", "status": "Light activity ({rate}%)"},
                    {"min_percent": 0, "emoji": ":zzz:", "status": ""},
                ],
            }
        )

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"Invalid saved settings in {path}. {exc}") from exc

    if not isinstance(data, dict):
        raise ConfigError(f"Invalid saved settings in {path}.")

    slack_raw = data.get("slack") if isinstance(data.get("slack"), dict) else {}
    saved_token = str(slack_raw.get("token", "") or "").strip()
    token = saved_token or os.environ.get("SLACK_USER_TOKEN", "").strip()
    return AppConfig.from_dict(data, resolved_token=token)


def save_config(config: AppConfig) -> Path:
    """Save UI settings atomically with owner-only file permissions (0o600)."""
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)

    payload: dict[str, Any] = {
        "slack": {
            "token": config.slack.token,
            "status_expiration_minutes": config.slack.status_expiration_minutes,
        },
        "tracking": {
            "window_minutes": _clean_number(config.tracking.window_minutes),
            "mode": config.tracking.mode,
            "update_interval_minutes": _clean_number(config.tracking.update_interval_minutes),
            "sample_interval_seconds": _clean_number(config.tracking.sample_interval_seconds),
            "config_reload_seconds": _clean_number(config.tracking.config_reload_seconds),
        },
        "rules": [
            {
                "min_percent": _clean_number(rule.min_percent),
                **(
                    {"max_percent": _clean_number(rule.max_percent)}
                    if rule.max_percent is not None
                    else {}
                ),
                "emoji": rule.emoji,
                "status": rule.status,
            }
            for rule in config.rules
        ],
    }

    temporary = path.with_suffix(".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, indent=2) + "\n")
    temporary.replace(path)
    return path


def reset_config() -> Path:
    """Reset saved UI settings back to defaults."""
    return save_config(AppConfig())


def _clean_number(value: float) -> int | float:
    return int(value) if float(value).is_integer() else float(value)


class SettingsWatcher:
    """Watches the internal UI settings store so running workers auto-reload UI saves."""

    def __init__(self) -> None:
        self._path = settings_path()
        self._config = load_config()
        self._signature = self._file_signature()

    @property
    def path(self) -> Path:
        return self._path

    @property
    def config(self) -> AppConfig:
        return self._config

    def _file_signature(self) -> tuple[int, int] | None:
        try:
            st = self._path.stat()
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return None

    def check_reload(self) -> tuple[bool, AppConfig, str | None]:
        """Reload settings if updated from the UI; keep previous settings if invalid."""
        sig = self._file_signature()
        if sig == self._signature:
            return False, self._config, None

        self._signature = sig
        try:
            new_config = load_config()
        except ConfigError as exc:
            return False, self._config, str(exc)

        self._config = new_config
        return True, self._config, None
