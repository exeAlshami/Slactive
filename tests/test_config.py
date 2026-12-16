"""Tests for domain config models and UI settings persistence."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from slactive.config import (
    AppConfig,
    ConfigError,
    SlackConfig,
    StatusRule,
    TrackingConfig,
    normalize_emoji,
)
from slactive.infrastructure import configuration


def test_normalize_emoji() -> None:
    assert normalize_emoji("fire") == ":fire:"
    assert normalize_emoji(":fire:") == ":fire:"
    assert normalize_emoji("  :coffee: ") == ":coffee:"
    assert normalize_emoji("") == ""
    assert normalize_emoji(None) == ""


def test_default_load_and_rule_matching(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SLACK_USER_TOKEN", raising=False)
    monkeypatch.setattr(configuration, "settings_path", lambda: tmp_path / "settings.json")

    cfg = configuration.load_config()
    assert cfg.slack.token == ""
    assert cfg.slack.status_expiration_minutes == 60
    assert cfg.tracking.window_minutes == 30.0
    assert cfg.coverage_warnings() == []

    r_high = cfg.match_rule(84.6)
    assert r_high is not None
    assert r_high.emoji == ":fire:"
    assert r_high.render_status(84.6) == "Deep work (85%)"

    r_low = cfg.match_rule(0.0)
    assert r_low is not None
    assert r_low.emoji == ":zzz:"
    assert r_low.render_status(0.0) == ""


def test_save_load_permissions_and_watcher(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SLACK_USER_TOKEN", raising=False)
    store = tmp_path / "settings.json"
    monkeypatch.setattr(configuration, "settings_path", lambda: store)

    cfg = AppConfig(
        slack=SlackConfig(token="xoxp-saved-in-ui", status_expiration_minutes=45),
        tracking=TrackingConfig(window_minutes=15, mode="rolling", update_interval_minutes=3),
        rules=(
            StatusRule(min_percent=50, emoji="rocket", status="Fast ({rate}%)"),
            StatusRule(min_percent=0, emoji="coffee", status=""),
        ),
    )
    saved = configuration.save_config(cfg)
    assert saved == store
    assert (store.stat().st_mode & 0o777) == 0o600

    loaded = configuration.load_config()
    assert loaded.slack.token == "xoxp-saved-in-ui"
    assert loaded.slack.status_expiration_minutes == 45
    assert loaded.tracking.mode == "rolling"
    assert loaded.rules[0].emoji == ":rocket:"

    watcher = configuration.SettingsWatcher()
    reloaded, _, err = watcher.check_reload()
    assert not reloaded and err is None

    # Update via save_config -> watcher detects hot-reload
    updated = AppConfig(
        slack=SlackConfig(token="xoxp-updated", status_expiration_minutes=0),
        tracking=TrackingConfig(window_minutes=20, mode="fixed"),
        rules=(StatusRule(min_percent=0, emoji=":fire:", status="Updated"),),
    )
    configuration.save_config(updated)
    os.utime(store, (store.stat().st_atime + 2, store.stat().st_mtime + 2))
    reloaded, new_cfg, err = watcher.check_reload()
    assert reloaded and err is None
    assert new_cfg.slack.token == "xoxp-updated"
    assert new_cfg.rules[0].emoji == ":fire:"


def test_coverage_warning_on_gap() -> None:
    cfg = AppConfig(
        rules=(
            StatusRule(min_percent=60, max_percent=100, emoji=":fire:"),
            StatusRule(min_percent=0, max_percent=40, emoji=":zzz:"),
        )
    )
    assert cfg.match_rule(50.0) is None
    assert any("41%-59%" in w for w in cfg.coverage_warnings())


def test_invalid_config_errors() -> None:
    with pytest.raises(ConfigError):
        TrackingConfig(mode="invalid")
    with pytest.raises(ConfigError):
        AppConfig(rules=())
