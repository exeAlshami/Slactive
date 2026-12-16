"""Smoke and interaction tests for the Tkinter ConfigWindow."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path

import pytest

from slactive.config import AppConfig
from slactive.desktop.controller import SettingsController
from slactive.desktop.settings import ConfigWindow


def test_config_window_tabs_rules_and_actions(tmp_path: Path) -> None:
    saved: list[AppConfig] = []
    cfg_path = tmp_path / "config.yaml"

    controller = SettingsController(
        load=AppConfig,
        save=lambda cfg: (saved.append(cfg), cfg_path)[1],
        start=lambda _p: "Slactive started in the background (PID 123).",
        stop=lambda: "Slactive stopped.",
        status=lambda: "Slactive is stopped.",
        test_auth=lambda _tok: {"ok": True, "team": "DevTeam", "user": "alshami"},
        launcher=lambda: ["slactive"],
        config_path=lambda: cfg_path,
    )

    try:
        window = ConfigWindow(controller=controller)
    except tk.TclError:
        pytest.skip("No desktop display available for Tk UI test.")

    try:
        assert window.pages.active_page == "rules"
        initial_count = len(window.rules_page.rows)
        assert initial_count == 4

        # Add a rule via UI
        window.rules_page.add_empty_row()
        assert len(window.rules_page.rows) == initial_count + 1

        # Switch tabs
        window.pages.show("tracking")
        assert window.pages.active_page == "tracking"
        window.pages.show("slack")
        assert window.pages.active_page == "slack"

        # Toggle token visibility & expiration checkbox
        window.slack_page.toggle_token_visibility()
        assert window.slack_page.toggle_button.cget("text") == "HIDE"
        window.slack_page.expiration_enabled.set(False)
        window.slack_page.toggle_expiration()
        assert window.slack_page.expiration_var.get() == "0"

        # Test Slack connection button callback
        window.test_slack_connection("xoxp-test")
        assert "alshami @ DevTeam" in window.status.get()

        # Save & start
        window.save()
        assert len(saved) == 1
        assert len(saved[0].rules) == initial_count + 1

        window.start()
        assert "PID 123" in window.status.get()

        window.stop()
        assert "stopped" in window.status.get().lower()
    finally:
        window.close()
