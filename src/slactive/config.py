"""Pure domain configuration models, validation, and rule matching."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class ConfigError(ValueError):
    """Raised when configuration values are missing or invalid."""


def normalize_emoji(emoji: str | None) -> str:
    """Normalize a Slack emoji shortcode (e.g. 'fire' -> ':fire:', '' -> '')."""
    if emoji is None:
        return ""
    cleaned = str(emoji).strip()
    if not cleaned:
        return ""
    if not cleaned.startswith(":"):
        cleaned = f":{cleaned}"
    if not cleaned.endswith(":"):
        cleaned = f"{cleaned}:"
    return cleaned


@dataclass(frozen=True)
class StatusRule:
    min_percent: float
    emoji: str
    status: str = ""
    max_percent: float | None = None

    def __post_init__(self) -> None:
        if not (0.0 <= self.min_percent <= 100.0):
            raise ConfigError(f"min_percent must be between 0 and 100, got {self.min_percent}.")
        if self.max_percent is not None:
            if not (0.0 <= self.max_percent <= 100.0):
                raise ConfigError(f"max_percent must be between 0 and 100, got {self.max_percent}.")
            if self.max_percent < self.min_percent:
                raise ConfigError(
                    f"max_percent ({self.max_percent}) cannot be less than "
                    f"min_percent ({self.min_percent})."
                )
        object.__setattr__(self, "emoji", normalize_emoji(self.emoji))
        object.__setattr__(self, "status", "" if self.status is None else str(self.status).strip())

    def matches(self, rate: float) -> bool:
        if rate < self.min_percent:
            return False
        if self.max_percent is not None and rate > self.max_percent:
            return False
        return True

    def render_status(self, rate: float) -> str:
        if not self.status:
            return ""
        rounded = int(round(rate))
        exact = f"{rate:.1f}"
        return self.status.replace("{rate}", str(rounded)).replace("{rate_exact}", exact)


@dataclass(frozen=True)
class SlackConfig:
    token: str = ""
    status_expiration_minutes: int = 60  # 0 means never auto-expire

    def __post_init__(self) -> None:
        if self.status_expiration_minutes < 0:
            raise ConfigError("slack.status_expiration_minutes must be >= 0.")


@dataclass(frozen=True)
class TrackingConfig:
    window_minutes: float = 30.0
    mode: str = "fixed"  # "fixed" or "rolling"
    update_interval_minutes: float = 5.0
    sample_interval_seconds: float = 1.0
    config_reload_seconds: float = 5.0

    def __post_init__(self) -> None:
        if self.window_minutes <= 0:
            raise ConfigError("tracking.window_minutes must be greater than 0.")
        if self.mode not in ("fixed", "rolling"):
            raise ConfigError("tracking.mode must be either 'fixed' or 'rolling'.")
        if self.update_interval_minutes <= 0:
            raise ConfigError("tracking.update_interval_minutes must be greater than 0.")
        if self.sample_interval_seconds <= 0 or self.sample_interval_seconds > 60:
            raise ConfigError(
                "tracking.sample_interval_seconds must be between 0 (exclusive) and 60."
            )
        if self.config_reload_seconds <= 0:
            raise ConfigError("tracking.config_reload_seconds must be greater than 0.")


DEFAULT_RULES: tuple[StatusRule, ...] = (
    StatusRule(min_percent=70, emoji=":fire:", status="Deep work ({rate}%)"),
    StatusRule(min_percent=40, emoji=":computer:", status="Active ({rate}%)"),
    StatusRule(min_percent=15, emoji=":coffee:", status="Light activity ({rate}%)"),
    StatusRule(min_percent=0, emoji=":zzz:", status=""),
)


@dataclass(frozen=True)
class AppConfig:
    slack: SlackConfig = SlackConfig()
    tracking: TrackingConfig = TrackingConfig()
    rules: tuple[StatusRule, ...] = DEFAULT_RULES

    def __post_init__(self) -> None:
        if not self.rules:
            raise ConfigError("'rules' must be a non-empty list of activity rules.")
        sorted_rules = tuple(sorted(self.rules, key=lambda r: r.min_percent, reverse=True))
        object.__setattr__(self, "rules", sorted_rules)

    def match_rule(self, rate: float) -> StatusRule | None:
        clamped = max(0.0, min(100.0, float(rate)))
        for rule in self.rules:
            if rule.matches(clamped):
                return rule
        return None

    def coverage_warnings(self) -> list[str]:
        """Return warnings if rules leave percentage gaps or duplicate min_percent entries."""
        warnings: list[str] = []
        seen_mins: set[float] = set()
        for rule in self.rules:
            if rule.min_percent in seen_mins:
                warnings.append(
                    f"Duplicate min_percent={rule.min_percent}% in rules; earlier rule will win."
                )
            seen_mins.add(rule.min_percent)

        uncovered = [p for p in range(0, 101) if self.match_rule(float(p)) is None]
        if uncovered:
            warnings.append(
                "Uncovered percentage ranges (Slack status will stay unchanged): "
                f"{_compress_int_ranges(uncovered)}"
            )
        return warnings

    @classmethod
    def from_dict(cls, data: dict[str, Any], resolved_token: str | None = None) -> AppConfig:
        """Build and validate AppConfig from a parsed mapping (YAML/JSON)."""
        if not isinstance(data, dict):
            raise ConfigError("Configuration root must be a mapping/object.")

        tracking_raw = data.get("tracking", {})
        if tracking_raw is None:
            tracking_raw = {}
        if not isinstance(tracking_raw, dict):
            raise ConfigError("'tracking' must be a mapping.")

        window_minutes = _as_float(
            tracking_raw.get("window_minutes", 30.0), "tracking.window_minutes"
        )
        mode = str(tracking_raw.get("mode", "fixed")).strip().lower()
        update_interval_minutes = _as_float(
            tracking_raw.get("update_interval_minutes", 5.0),
            "tracking.update_interval_minutes",
        )
        sample_interval_seconds = _as_float(
            tracking_raw.get("sample_interval_seconds", 1.0),
            "tracking.sample_interval_seconds",
        )
        config_reload_seconds = _as_float(
            tracking_raw.get("config_reload_seconds", 5.0),
            "tracking.config_reload_seconds",
        )
        tracking = TrackingConfig(
            window_minutes=window_minutes,
            mode=mode,
            update_interval_minutes=update_interval_minutes,
            sample_interval_seconds=sample_interval_seconds,
            config_reload_seconds=config_reload_seconds,
        )

        slack_raw = data.get("slack", {})
        if slack_raw is None:
            slack_raw = {}
        if not isinstance(slack_raw, dict):
            raise ConfigError("'slack' must be a mapping.")

        raw_token = str(slack_raw.get("token", "") or "").strip()
        token = raw_token if resolved_token is None else resolved_token.strip()

        exp_raw = slack_raw.get("status_expiration_minutes", "auto")
        if isinstance(exp_raw, str) and exp_raw.strip().lower() == "auto":
            base_minutes = (
                window_minutes
                if mode == "fixed"
                else max(window_minutes, update_interval_minutes)
            )
            expiration_minutes = max(1, int(round(base_minutes * 2)))
        else:
            exp_val = _as_float(exp_raw, "slack.status_expiration_minutes")
            if exp_val < 0:
                raise ConfigError(
                    "'slack.status_expiration_minutes' must be >= 0 or 'auto'."
                )
            expiration_minutes = int(round(exp_val))

        slack = SlackConfig(
            token=token,
            status_expiration_minutes=expiration_minutes,
        )

        rules_raw = data.get("rules")
        if not isinstance(rules_raw, list) or not rules_raw:
            raise ConfigError("'rules' must be a non-empty list of activity rules.")

        parsed_rules: list[StatusRule] = []
        for idx, item in enumerate(rules_raw):
            if not isinstance(item, dict):
                raise ConfigError(f"'rules[{idx}]' must be a mapping.")
            if "min_percent" not in item:
                raise ConfigError(f"'rules[{idx}]' is missing required key 'min_percent'.")
            if "emoji" not in item:
                raise ConfigError(f"'rules[{idx}]' is missing required key 'emoji'.")

            min_p = _as_float(item["min_percent"], f"rules[{idx}].min_percent")
            max_p: float | None = None
            if item.get("max_percent") is not None:
                max_p = _as_float(item["max_percent"], f"rules[{idx}].max_percent")

            parsed_rules.append(
                StatusRule(
                    min_percent=min_p,
                    max_percent=max_p,
                    emoji=normalize_emoji(item.get("emoji")),
                    status="" if item.get("status") is None else str(item.get("status")).strip(),
                )
            )

        return cls(slack=slack, tracking=tracking, rules=tuple(parsed_rules))


def _as_float(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"'{field_name}' must be a number, got {type(value).__name__}.")
    return float(value)


def _compress_int_ranges(values: list[int]) -> str:
    if not values:
        return ""
    parts: list[str] = []
    start = prev = values[0]
    for value in values[1:]:
        if value == prev + 1:
            prev = value
        else:
            parts.append(f"{start}%" if start == prev else f"{start}%-{prev}%")
            start = prev = value
    parts.append(f"{start}%" if start == prev else f"{start}%-{prev}%")
    return ", ".join(parts)
