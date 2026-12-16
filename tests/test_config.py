"""Tests for domain config models, YAML/JSON persistence, and hot-reload."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from slactive.config import ConfigError, normalize_emoji
from slactive.infrastructure.configuration import ConfigWatcher, load_config, write_starter_config


def test_normalize_emoji() -> None:
    assert normalize_emoji("fire") == ":fire:"
    assert normalize_emoji(":fire:") == ":fire:"
    assert normalize_emoji("  :coffee: ") == ":coffee:"
    assert normalize_emoji("") == ""
    assert normalize_emoji(None) == ""


def test_load_yaml_and_rule_matching(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SLACK_USER_TOKEN", raising=False)
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(
        """
slack:
  token: "xoxp-test-token"
  status_expiration_minutes: auto
tracking:
  window_minutes: 30
  mode: fixed
rules:
  - min_percent: 0
    emoji: zzz
  - min_percent: 70
    emoji: ":fire:"
    status: "Deep work ({rate}% / {rate_exact}%)"
  - min_percent: 30
    emoji: ":computer:"
    status: "Working"
""",
        encoding="utf-8",
    )

    cfg = load_config(cfg_file)
    assert cfg.slack.token == "xoxp-test-token"
    assert cfg.slack.status_expiration_minutes == 60
    assert cfg.tracking.window_minutes == 30.0
    assert cfg.coverage_warnings() == []

    r_high = cfg.match_rule(84.6)
    assert r_high is not None
    assert r_high.emoji == ":fire:"
    assert r_high.render_status(84.6) == "Deep work (85% / 84.6%)"

    r_mid = cfg.match_rule(30.0)
    assert r_mid is not None
    assert r_mid.emoji == ":computer:"
    assert r_mid.render_status(30.0) == "Working"

    r_low = cfg.match_rule(0.0)
    assert r_low is not None
    assert r_low.emoji == ":zzz:"
    assert r_low.render_status(0.0) == ""


def test_load_json_and_dotenv_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SLACK_USER_TOKEN", raising=False)
    (tmp_path / ".env").write_text('SLACK_USER_TOKEN="xoxp-from-dotenv"\n', encoding="utf-8")
    cfg_file = tmp_path / "config.json"
    cfg_file.write_text(
        json.dumps(
            {
                "slack": {"token": "xoxp-from-file", "status_expiration_minutes": 0},
                "tracking": {
                    "window_minutes": 10,
                    "mode": "rolling",
                    "update_interval_minutes": 2,
                },
                "rules": [
                    {"min_percent": 50, "max_percent": 100, "emoji": "rocket", "status": "Fast"},
                    {"min_percent": 0, "max_percent": 49, "emoji": "coffee"},
                ],
            }
        ),
        encoding="utf-8",
    )

    cfg = load_config(cfg_file)
    assert cfg.slack.token == "xoxp-from-dotenv"
    assert cfg.slack.status_expiration_minutes == 0
    assert cfg.tracking.mode == "rolling"

    monkeypatch.setenv("SLACK_USER_TOKEN", "xoxp-from-env")
    cfg2 = load_config(cfg_file)
    assert cfg2.slack.token == "xoxp-from-env"


def test_coverage_warning_on_gap(tmp_path: Path) -> None:
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(
        """
rules:
  - min_percent: 60
    max_percent: 100
    emoji: ":fire:"
  - min_percent: 0
    max_percent: 40
    emoji: ":zzz:"
""",
        encoding="utf-8",
    )
    cfg = load_config(cfg_file)
    assert cfg.match_rule(50.0) is None
    assert any("41%-59%" in w for w in cfg.coverage_warnings())


def test_invalid_config_errors(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text("tracking:\n  mode: invalid\nrules: []\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(bad)


def test_write_starter_config_and_hot_reload(tmp_path: Path) -> None:
    cfg_file = write_starter_config(tmp_path / "config.yaml")
    assert cfg_file.is_file()

    with pytest.raises(ConfigError):
        write_starter_config(cfg_file, force=False)

    watcher = ConfigWatcher(cfg_file)
    assert len(watcher.config.rules) == 4

    reloaded, _, err = watcher.check_reload()
    assert not reloaded and err is None

    # Invalid edit -> error returned, previous valid config kept
    cfg_file.write_text("rules: []\n", encoding="utf-8")
    os.utime(cfg_file, (cfg_file.stat().st_atime + 2, cfg_file.stat().st_mtime + 2))
    reloaded, cfg, err = watcher.check_reload()
    assert not reloaded and err is not None
    assert len(cfg.rules) == 4

    # Valid edit -> reloaded cleanly
    cfg_file.write_text(
        "rules:\n  - min_percent: 0\n    emoji: ':fire:'\n    status: 'Updated'\n",
        encoding="utf-8",
    )
    os.utime(cfg_file, (cfg_file.stat().st_atime + 4, cfg_file.stat().st_mtime + 4))
    reloaded, cfg, err = watcher.check_reload()
    assert reloaded and err is None
    assert cfg.rules[0].emoji == ":fire:"
    assert cfg.rules[0].status == "Updated"
