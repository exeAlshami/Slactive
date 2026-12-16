"""Slack authentication token and status expiration controls."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable

from slactive.config import AppConfig
from slactive.desktop.theme import CREAM, FONT, GREEN, INK, MONO, MUTED, PURPLE, YELLOW
from slactive.desktop.widgets import make_inline_button


class SlackPage:
    def __init__(
        self,
        parent: tk.Misc,
        config: AppConfig,
        on_test_connection: Callable[[str], None] | None = None,
    ) -> None:
        self.frame = tk.Frame(parent, bg="white")
        self.frame.columnconfigure(0, weight=1)
        self._on_test_connection = on_test_connection

        self.token_var = tk.StringVar(value=config.slack.token)
        self.expiration_var = tk.StringVar(value=str(config.slack.status_expiration_minutes))
        self.expiration_enabled = tk.BooleanVar(value=config.slack.status_expiration_minutes > 0)
        self._saved_expiration = config.slack.status_expiration_minutes or 60
        self._token_visible = False

        tk.Label(
            self.frame,
            text="SLACK USER OAUTH TOKEN",
            bg="white",
            fg=INK,
            font=(FONT, 8, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 7))

        token_row = tk.Frame(self.frame, bg="white")
        token_row.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        token_row.columnconfigure(0, weight=1)

        self.token_entry = tk.Entry(
            token_row,
            textvariable=self.token_var,
            show="•",
            bg=CREAM,
            fg=INK,
            insertbackground=INK,
            selectbackground=YELLOW,
            selectforeground=INK,
            font=(MONO, 9),
            relief="flat",
            highlightbackground=INK,
            highlightcolor=INK,
            highlightthickness=2,
        )
        self.token_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6), ipady=4)

        toggle_shadow, self.toggle_button = make_inline_button(
            token_row, "SHOW", self.toggle_token_visibility, PURPLE, padx=8, pady=3
        )
        toggle_shadow.grid(row=0, column=1, sticky="e")

        # Auto-expiration row (matching Niggler's checkbox + spinbox pattern)
        tk.Label(
            self.frame,
            text="Auto-clear status after (min)",
            bg="white",
            fg=INK,
            font=(FONT, 10),
        ).grid(row=2, column=0, sticky="w", padx=(0, 16), pady=5)

        exp_controls = tk.Frame(self.frame, bg="white")
        exp_controls.grid(row=2, column=1, sticky="e")

        tk.Checkbutton(
            exp_controls,
            variable=self.expiration_enabled,
            command=self.toggle_expiration,
            bg="white",
            activebackground="white",
            selectcolor=GREEN,
            relief="flat",
            borderwidth=0,
            takefocus=True,
        ).pack(side="left", padx=(0, 6))

        self.expiration_spinbox = tk.Spinbox(
            exp_controls,
            from_=0,
            to=10080,
            width=6,
            textvariable=self.expiration_var,
            bg=CREAM,
            fg=INK,
            insertbackground=INK,
            selectbackground=YELLOW,
            selectforeground=INK,
            disabledbackground="#f0eadb",
            disabledforeground=MUTED,
            buttonbackground=YELLOW,
            font=(MONO, 11, "bold"),
            relief="flat",
            highlightbackground=INK,
            highlightcolor=INK,
            highlightthickness=2,
        )
        self.expiration_spinbox.pack(side="left")
        self.expiration_spinbox.config(
            state="normal" if self.expiration_enabled.get() else "disabled"
        )

        # Test connection button
        test_row = tk.Frame(self.frame, bg="white")
        test_row.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        test_shadow, self.test_button = make_inline_button(
            test_row, "TEST CONNECTION", self._trigger_test, GREEN, padx=10, pady=4
        )
        test_shadow.pack(side="left")

        tk.Label(
            self.frame,
            text="Requires a User OAuth Token (xoxp-) with scope: users.profile:write.\n"
            "Uncheck auto-clear to keep status until manually changed.",
            bg="white",
            fg=MUTED,
            font=(FONT, 8),
            justify="left",
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))

    def toggle_token_visibility(self) -> None:
        self._token_visible = not self._token_visible
        self.token_entry.config(show="" if self._token_visible else "•")
        self.toggle_button.config(text="HIDE" if self._token_visible else "SHOW")

    def toggle_expiration(self) -> None:
        if self.expiration_enabled.get():
            self.expiration_var.set(str(self._saved_expiration))
            self.expiration_spinbox.config(state="normal")
        else:
            try:
                current = int(float(self.expiration_var.get()))
                if current > 0:
                    self._saved_expiration = current
            except ValueError:
                pass
            self.expiration_var.set("0")
            self.expiration_spinbox.config(state="disabled")

    def _trigger_test(self) -> None:
        if self._on_test_connection is not None:
            self._on_test_connection(self.token_var.get().strip())

    def values(self) -> dict[str, str]:
        return {
            "token": self.token_var.get(),
            "status_expiration_minutes": self.expiration_var.get(),
        }
