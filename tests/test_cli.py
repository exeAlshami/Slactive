"""Tests for Typer CLI commands."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

from slactive.cli import app

runner = CliRunner()


def test_cli_version() -> None:
    res = runner.invoke(app, ["--version"])
    assert res.exit_code == 0
    assert "slactive 0.1.0" in res.stdout


def test_cli_config_init_and_show(tmp_path: Path) -> None:
    cfg = tmp_path / "custom.yaml"
    res_init = runner.invoke(app, ["config", "init", "--output", str(cfg)])
    assert res_init.exit_code == 0
    assert cfg.is_file()

    res_show = runner.invoke(app, ["config", "show", "--config", str(cfg)])
    assert res_show.exit_code == 0
    assert ":fire:" in res_show.stdout
    assert "70% - 100%" in res_show.stdout
    assert "40% - <70%" in res_show.stdout


def test_cli_start_stop_status_delegates_to_runtime(tmp_path: Path) -> None:
    cfg = tmp_path / "config.yaml"
    runner.invoke(app, ["config", "init", "--output", str(cfg)])

    with patch("slactive.commands.service.start_service", return_value="Started (PID 99)."):
        res = runner.invoke(app, ["start", "--config", str(cfg), "--dry-run"])
        assert res.exit_code == 0
        assert "PID 99" in res.stdout

    with patch("slactive.commands.service.service_status", return_value="Slactive is running."):
        res = runner.invoke(app, ["status"])
        assert res.exit_code == 0
        assert "running" in res.stdout

    with patch("slactive.commands.service.stop_service", return_value="Slactive stopped."):
        res = runner.invoke(app, ["stop"])
        assert res.exit_code == 0
        assert "stopped" in res.stdout
