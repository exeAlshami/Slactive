"""Compose settings pages and connect user actions to the Slactive service."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from pathlib import Path

from slactive.desktop.about import show_about
from slactive.desktop.controller import SettingsController
from slactive.desktop.rules_page import RulesPage
from slactive.desktop.slack_page import SlackPage
from slactive.desktop.tabs import TabPages
from slactive.desktop.theme import CORAL, CREAM, FONT, GREEN, INK, PURPLE, YELLOW
from slactive.desktop.tracking_page import TrackingPage
from slactive.desktop.widgets import make_button
from slactive.runtime import create_settings_controller


class ConfigWindow:
    def __init__(
        self,
        controller: SettingsController | None = None,
        config_path: Path | None = None,
    ) -> None:
        self.controller = (
            controller
            if controller is not None
            else create_settings_controller(config_path=config_path)
        )
        self.root = tk.Tk(className="Slactive")
        self.root.tk.call("tk", "appname", "Slactive")
        self.root.title("Slactive")
        self.root.resizable(False, False)
        self.root.configure(bg=CREAM)

        config, message = self.controller.load()
        self.status = tk.StringVar(value=message)

        panel = tk.Frame(self.root, bg=CREAM, padx=18, pady=16)
        panel.pack(fill="both", expand=True)

        header = tk.Frame(panel, bg=CREAM)
        header.pack(fill="x", pady=(0, 14))
        tk.Label(header, text="SLACTIVE", bg=CREAM, fg=INK, font=(FONT, 22, "bold")).pack(
            side="left"
        )
        tk.Label(
            header,
            text="ACTIVITY CTRL",
            bg=PURPLE,
            fg=INK,
            font=(FONT, 8, "bold"),
            padx=8,
            pady=5,
            highlightbackground=INK,
            highlightthickness=2,
        ).pack(side="right")

        pages = TabPages(panel)
        self.rules_page = RulesPage(pages.content, config)
        self.tracking_page = TrackingPage(pages.content, config)
        self.slack_page = SlackPage(
            pages.content,
            config,
            on_test_connection=self.test_slack_connection,
        )
        pages.add("rules", "RULES", self.rules_page, YELLOW)
        pages.add("tracking", "TRACKING", self.tracking_page, PURPLE)
        pages.add("slack", "SLACK", self.slack_page, GREEN)
        self.pages = pages

        buttons = tk.Frame(panel, bg=CREAM)
        buttons.pack(fill="x")
        buttons.columnconfigure((0, 1), weight=1, uniform="actions")
        self.start_button = make_button(buttons, "START", self.start, GREEN, 0, 0)
        make_button(buttons, "STOP", self.stop, CORAL, 0, 1)
        make_button(buttons, "SAVE", self.save, YELLOW, 1, 0)
        make_button(buttons, "COPY COMMAND", self.copy_command, PURPLE, 1, 1)

        tk.Label(
            panel,
            text="Start saves settings and runs in the background.\n"
            "Save hot-reloads rules without restarting.",
            justify="left",
            bg=CREAM,
            fg=INK,
            font=(FONT, 8),
        ).pack(anchor="w", pady=(8, 0))

        tk.Label(
            panel,
            textvariable=self.status,
            bg=CREAM,
            fg=INK,
            font=(FONT, 8),
            wraplength=420,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(8, 0))

        tk.Button(
            panel,
            text="ⓘ",
            command=self.show_info,
            bg=CREAM,
            fg=INK,
            activebackground=CREAM,
            activeforeground=INK,
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            font=(FONT, 9),
            padx=2,
            pady=0,
            cursor="hand2",
        ).pack(anchor="e", pady=(4, 0))

        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def show_info(self) -> None:
        show_about(self.root, config_path=self.controller.config_path())

    def read_config(self):
        return self.controller.read_config(
            self.tracking_page.values(),
            self.slack_page.values(),
            self.rules_page.values(),
        )

    def save(self) -> None:
        self.perform(lambda: self.controller.save(self.read_config()))

    def start(self) -> None:
        self.perform(lambda: self.controller.start(self.read_config()))

    def stop(self) -> None:
        self.perform(self.controller.stop)

    def test_slack_connection(self, token: str) -> None:
        self.perform(lambda: self.controller.test_slack(token))

    def copy_command(self) -> None:
        try:
            command = self.controller.command(self.read_config())
            self.root.clipboard_clear()
            self.root.clipboard_append(command)
            self.root.update_idletasks()
            self.status.set("Command copied. Paste into Startup Applications.")
        except (ValueError, OSError, tk.TclError) as exc:
            self.status.set(str(exc))

    def perform(self, action: Callable[[], str]) -> None:
        try:
            self.status.set(action())
        except (ValueError, OSError, RuntimeError) as exc:
            self.status.set(str(exc))

    def close(self) -> None:
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()
