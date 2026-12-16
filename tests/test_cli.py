"""Tests for Typer CLI commands."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from slactive.cli import app
from slactive.infrastructure import configuration

runner = CliRunner()


def test_cli_version() -> None:
    res = runner.invoke(app, ["--version"])
    assert res.exit_code == 0
    assert "slactive 0.1.0" in res.stdout


def test_cli_config_show_and_reset(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(configuration, "settings_path", lambda: tmp_path / "settings.json")

    res_show = runner.invoke(app, ["config", "show"])
    assert res_show.exit_code == 0
    assert ":fire:" in res_show.stdout
    assert "70% - 100%" in res_show.stdout
    assert "40% - <70%" in res_show.stdout

    res_reset = runner.invoke(app, ["config", "reset"])
    assert res_reset.exit_code == 0
    assert "reset" in res_reset.stdout.lower()


def test_cli_start_stop_status_delegates_to_runtime() -> None:
    with patch("slactive.commands.service.start_service", return_value="Started (PID 99)."):
        res = runner.invoke(app, ["start", "--dry-run"])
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
