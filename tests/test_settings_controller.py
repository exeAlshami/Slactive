"""Tests for the Tk-free SettingsController."""

from __future__ import annotations

from pathlib import Path

import pytest

from slactive.config import AppConfig, SlackConfig, StatusRule, TrackingConfig
from slactive.desktop.controller import SettingsController


def _make_controller(tmp_path: Path):
    saved: list[AppConfig] = []
    started: list[Path] = []
    cfg_path = tmp_path / "config.yaml"

    def save(cfg: AppConfig) -> Path:
        saved.append(cfg)
        return cfg_path

    def start(path: Path) -> str:
        started.append(path)
        return "Slactive started in the background (PID 777)."

    controller = SettingsController(
        load=lambda: AppConfig(
            slack=SlackConfig(token="xoxp-abc", status_expiration_minutes=45),
            tracking=TrackingConfig(window_minutes=20, mode="fixed"),
            rules=(StatusRule(min_percent=50, emoji=":fire:", status="Hot"),),
        ),
        save=save,
        start=start,
        stop=lambda: "Slactive stopped.",
        status=lambda: "Slactive is stopped.",
        test_auth=lambda token: {"ok": True, "team": "Acme", "user": "alshami"},
        launcher=lambda: ["slactive"],
        config_path=lambda: cfg_path,
    )
    return controller, saved, started, cfg_path


def test_controller_load_read_save_start_stop(tmp_path: Path) -> None:
    controller, saved, started, cfg_path = _make_controller(tmp_path)

    cfg, msg = controller.load()
    assert cfg.tracking.window_minutes == 20.0
    assert "stopped" in msg.lower()

    parsed = controller.read_config(
        tracking_values={
            "window_minutes": "30",
            "mode": "rolling",
            "update_interval_minutes": "5",
            "sample_interval_seconds": "1",
        },
        slack_values={"token": "xoxp-new", "status_expiration_minutes": "60"},
        rule_rows=[
            {"min_percent": "70", "emoji": "fire", "status": "Deep ({rate}%)"},
            {"min_percent": "0", "emoji": ":zzz:", "status": ""},
        ],
    )
    assert parsed.tracking.mode == "rolling"
    assert parsed.rules[0].emoji == ":fire:"
    assert parsed.rules[1].emoji == ":zzz:"

    save_msg = controller.save(parsed)
    assert "saved" in save_msg.lower()
    assert len(saved) == 1

    start_msg = controller.start(parsed)
    assert "PID 777" in start_msg
    assert started == [cfg_path]

    assert controller.stop() == "Slactive stopped."
    assert "alshami @ Acme" in controller.test_slack("xoxp-new")
    assert f"--config {cfg_path}" in controller.command(parsed)


def test_controller_validation_errors(tmp_path: Path) -> None:
    controller, *_ = _make_controller(tmp_path)
    with pytest.raises(ValueError):
        controller.read_config(
            tracking_values={
                "window_minutes": "abc",
                "mode": "fixed",
                "update_interval_minutes": "5",
                "sample_interval_seconds": "1",
            },
            slack_values={"token": "", "status_expiration_minutes": "0"},
            rule_rows=[{"min_percent": "0", "emoji": ":zzz:", "status": ""}],
        )
