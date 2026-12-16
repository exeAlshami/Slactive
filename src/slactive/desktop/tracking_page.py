"""Activity timeframe and Hubstaff-style tracking controls."""

from __future__ import annotations

import tkinter as tk

from slactive.config import AppConfig
from slactive.desktop.theme import CREAM, FONT, INK, MONO, MUTED, YELLOW


class TrackingPage:
    def __init__(self, parent: tk.Misc, config: AppConfig) -> None:
        self.frame = tk.Frame(parent, bg="white")
        self.frame.columnconfigure(0, weight=1)

        t = config.tracking
        self._config_reload_seconds = t.config_reload_seconds
        self.fields: dict[str, tk.StringVar] = {
            "window_minutes": tk.StringVar(value=_fmt_num(t.window_minutes)),
            "mode": tk.StringVar(value=t.mode),
            "update_interval_minutes": tk.StringVar(value=_fmt_num(t.update_interval_minutes)),
            "sample_interval_seconds": tk.StringVar(value=_fmt_num(t.sample_interval_seconds)),
        }

        tk.Label(
            self.frame,
            text="HUBSTAFF-STYLE TIMEFRAME",
            bg="white",
            fg=INK,
            font=(FONT, 8, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 7))

        # Window minutes
        tk.Label(self.frame, text="Window timeframe (minutes)", bg="white", fg=INK, font=(FONT, 10)).grid(
            row=1, column=0, sticky="w", padx=(0, 16), pady=5
        )
        self._make_spinbox(self.frame, self.fields["window_minutes"], 1, 1440).grid(
            row=1, column=1, sticky="e"
        )

        # Mode dropdown
        tk.Label(self.frame, text="Calculation mode", bg="white", fg=INK, font=(FONT, 10)).grid(
            row=2, column=0, sticky="w", padx=(0, 16), pady=5
        )
        mode_menu = tk.OptionMenu(
            self.frame,
            self.fields["mode"],
            "fixed",
            "rolling",
            command=lambda _val: self._sync_rolling_state(),
        )
        mode_menu.config(
            bg=CREAM,
            fg=INK,
            activebackground=YELLOW,
            activeforeground=INK,
            relief="flat",
            highlightbackground=INK,
            highlightthickness=2,
            font=(FONT, 9, "bold"),
            width=9,
        )
        mode_menu["menu"].config(
            bg=CREAM,
            fg=INK,
            activebackground=YELLOW,
            activeforeground=INK,
            font=(FONT, 9, "bold"),
            bd=0,
        )
        mode_menu.grid(row=2, column=1, sticky="e")

        # Rolling update interval
        tk.Label(
            self.frame,
            text="Rolling update every (min)",
            bg="white",
            fg=INK,
            font=(FONT, 10),
        ).grid(row=3, column=0, sticky="w", padx=(0, 16), pady=5)
        self.rolling_spinbox = self._make_spinbox(
            self.frame, self.fields["update_interval_minutes"], 1, 1440
        )
        self.rolling_spinbox.grid(row=3, column=1, sticky="e")

        # Sample interval seconds
        tk.Label(
            self.frame,
            text="Sample input every (sec)",
            bg="white",
            fg=INK,
            font=(FONT, 10),
        ).grid(row=4, column=0, sticky="w", padx=(0, 16), pady=5)
        self._make_spinbox(self.frame, self.fields["sample_interval_seconds"], 1, 60).grid(
            row=4, column=1, sticky="e"
        )

        tk.Label(
            self.frame,
            text="Fixed: updates once at the end of every window (exact Hubstaff blocks).\n"
            "Rolling: sliding window updated every rolling interval.",
            bg="white",
            fg=MUTED,
            font=(FONT, 8),
            justify="left",
        ).grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 0))

        self._sync_rolling_state()

    def _make_spinbox(
        self, parent: tk.Misc, variable: tk.StringVar, from_: int, to: int
    ) -> tk.Spinbox:
        return tk.Spinbox(
            parent,
            from_=from_,
            to=to,
            width=6,
            textvariable=variable,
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

    def _sync_rolling_state(self) -> None:
        state = "normal" if self.fields["mode"].get() == "rolling" else "disabled"
        self.rolling_spinbox.config(state=state)

    def values(self) -> dict[str, object]:
        data: dict[str, object] = {name: var.get() for name, var in self.fields.items()}
        data["config_reload_seconds"] = self._config_reload_seconds
        return data


def _fmt_num(val: float) -> str:
    return str(int(val)) if float(val).is_integer() else str(val)
