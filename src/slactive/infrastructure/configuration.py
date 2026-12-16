"""Persist, resolve, load, and watch YAML/JSON configuration files outside core."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import yaml
from platformdirs import user_config_path

from slactive.config import AppConfig, ConfigError

STARTER_CONFIG = """\
# Slactive configuration file
# Changes to this file are automatically reloaded while Slactive is running.

slack:
  # Recommended: leave this empty and set SLACK_USER_TOKEN in your environment or .env file.
  # Must be a Slack User OAuth Token (starts with "xoxp-") with scope: users.profile:write
  token: ""

  # Automatically clear the Slack status after N minutes if Slactive stops running
  # (e.g. when you lock or shut down your computer).
  # Set to 0 to never auto-expire, or "auto" for 2x window_minutes.
  status_expiration_minutes: auto

tracking:
  # Time frame (in minutes) used to calculate your activity percentage (Hubstaff uses 10).
  window_minutes: 30

  # Calculation mode:
  # - "fixed"   (Hubstaff-style): accumulates active seconds for each window_minutes block
  #             and updates Slack at the end of every block.
  # - "rolling": continuously tracks a sliding window of the last window_minutes and
  #             updates Slack every update_interval_minutes.
  mode: fixed

  # Only used when mode is "rolling" (ignored in "fixed" mode).
  update_interval_minutes: 5

  # How often to check mouse/keyboard idle state (seconds).
  # 1.0 matches Hubstaff's per-second active/inactive calculation.
  sample_interval_seconds: 1.0

  # How often (seconds) to check if this config file was modified and hot-reload it.
  config_reload_seconds: 5.0

# Percentage tiers -> Slack emoji & optional status text.
#
# Rules are matched from highest min_percent to lowest.
# - min_percent: minimum activity % (0-100, inclusive) to trigger this rule.
# - max_percent: (optional) upper bound % (inclusive). Omit for gap-free ranges.
# - emoji: Slack emoji shortcode (e.g. ":fire:" or "fire"). Use "" to clear the icon.
# - status: (optional) custom status text (max 100 chars). Omit or use "" for icon-only.
#           Supports placeholders: {rate} (rounded int, e.g. 74) and {rate_exact} (e.g. 74.2).
rules:
  - min_percent: 70
    emoji: ":fire:"
    status: "Deep work ({rate}%)"

  - min_percent: 40
    emoji: ":computer:"
    status: "Active ({rate}%)"

  - min_percent: 15
    emoji: ":coffee:"
    status: "Light activity ({rate}%)"

  - min_percent: 0
    emoji: ":zzz:"
    status: ""
"""


def default_user_config_path() -> Path:
    """Return the XDG/OS-standard user config path (~/.config/slactive/config.yaml)."""
    return user_config_path("slactive", appauthor=False) / "config.yaml"


def resolve_config_path(explicit_path: str | Path | None = None) -> Path:
    """Resolve config path: explicit path -> local ./config.yaml -> user config path."""
    if explicit_path is not None:
        return Path(explicit_path).expanduser().resolve()

    local_yaml = Path.cwd() / "config.yaml"
    if local_yaml.is_file():
        return local_yaml.resolve()

    local_json = Path.cwd() / "config.json"
    if local_json.is_file():
        return local_json.resolve()

    return default_user_config_path()


def load_dotenv_file(path: Path) -> dict[str, str]:
    """Parse simple KEY=VALUE pairs from a .env file without external deps."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def _env_or_dotenv_token(config_path: Path) -> str:
    env_token = os.environ.get("SLACK_USER_TOKEN", "").strip()
    if env_token:
        return env_token

    for candidate in (config_path.parent / ".env", Path.cwd() / ".env"):
        dotenv_vals = load_dotenv_file(candidate)
        token = dotenv_vals.get("SLACK_USER_TOKEN", "").strip()
        if token:
            return token

    return ""


def _resolve_token(raw_token: str, config_path: Path) -> str:
    env_token = _env_or_dotenv_token(config_path)
    if env_token:
        return env_token
    return raw_token.strip()


def save_config(config: AppConfig, path: str | Path | None = None) -> Path:
    """Persist an AppConfig atomically to YAML or JSON."""
    target = resolve_config_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    # Avoid duplicating an env/.env token into config.yaml when unchanged
    env_token = _env_or_dotenv_token(target)
    token_to_write = "" if (env_token and config.slack.token == env_token) else config.slack.token

    payload: dict[str, Any] = {
        "slack": {
            "token": token_to_write,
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

    if target.suffix.lower() == ".json":
        rendered = json.dumps(payload, indent=2) + "\n"
    else:
        rendered = yaml.safe_dump(payload, sort_keys=False, allow_unicode=True)

    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(rendered, encoding="utf-8")
    temporary.replace(target)
    return target


def _clean_number(value: float) -> int | float:
    return int(value) if float(value).is_integer() else float(value)


def _parse_raw_file(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigError(
            f"Configuration file not found: {path}. "
            "Run `slactive config init` to create a starter config."
        )
    text = path.read_text(encoding="utf-8")
    try:
        if path.suffix.lower() == ".json":
            data = json.loads(text)
        else:
            data = yaml.safe_load(text)
    except (yaml.YAMLError, json.JSONDecodeError) as exc:
        raise ConfigError(f"Failed to parse {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ConfigError(f"Configuration root in {path} must be a mapping/object.")
    return data


def load_config(path: str | Path | None = None) -> AppConfig:
    """Load and validate an AppConfig from YAML or JSON."""
    config_path = resolve_config_path(path)
    data = _parse_raw_file(config_path)
    slack_raw = data.get("slack") if isinstance(data.get("slack"), dict) else {}
    raw_token = str(slack_raw.get("token", "") or "")
    token = _resolve_token(raw_token, config_path)
    return AppConfig.from_dict(data, resolved_token=token)


def write_starter_config(path: str | Path | None = None, force: bool = False) -> Path:
    """Write a starter YAML configuration file atomically."""
    target = (
        Path(path).expanduser().resolve()
        if path is not None
        else default_user_config_path()
    )
    if target.exists() and not force:
        raise ConfigError(f"File already exists: {target} (pass --force to overwrite).")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(STARTER_CONFIG, encoding="utf-8")
    temporary.replace(target)
    return target


class ConfigWatcher:
    """Watches a config file on disk and hot-reloads it only when modified."""

    def __init__(self, path: str | Path | None = None) -> None:
        self._path = resolve_config_path(path)
        self._config = load_config(self._path)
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
        """Reload config if modified on disk; keep previous config if invalid."""
        sig = self._file_signature()
        if sig is None:
            return False, self._config, f"Config file temporarily unavailable: {self._path}"
        if sig == self._signature:
            return False, self._config, None

        self._signature = sig
        try:
            new_config = load_config(self._path)
        except ConfigError as exc:
            return False, self._config, str(exc)

        self._config = new_config
        return True, self._config, None
