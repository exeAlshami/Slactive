"""Interactive percentage-tier rules editor page."""

from __future__ import annotations

import tkinter as tk

from slactive.config import AppConfig, StatusRule
from slactive.desktop.theme import CORAL, CREAM, FONT, INK, MONO, MUTED, YELLOW
from slactive.desktop.widgets import make_inline_button


class RulesPage:
    def __init__(self, parent: tk.Misc, config: AppConfig) -> None:
        self.frame = tk.Frame(parent, bg="white")
        self.rows: list[dict[str, object]] = []

        header_row = tk.Frame(self.frame, bg="white")
        header_row.pack(fill="x", pady=(0, 6))
        tk.Label(
            header_row,
            text="ACTIVITY PERCENTAGE RULES",
            bg="white",
            fg=INK,
            font=(FONT, 8, "bold"),
        ).pack(side="left")

        add_shadow, self.add_button = make_inline_button(
            header_row, "+ ADD RULE", self.add_empty_row, YELLOW, padx=8, pady=3
        )
        add_shadow.pack(side="right")

        columns = tk.Frame(self.frame, bg="white")
        columns.pack(fill="x", pady=(0, 4))
        columns.columnconfigure(0, minsize=68)
        columns.columnconfigure(1, minsize=108)
        columns.columnconfigure(2, weight=1)
        columns.columnconfigure(3, minsize=34)

        for col, text in enumerate(("MIN %", "EMOJI", "STATUS (OPTIONAL)", "")):
            tk.Label(
                columns,
                text=text,
                bg="white",
                fg=MUTED,
                font=(FONT, 7, "bold"),
                anchor="w",
            ).grid(row=0, column=col, sticky="w", padx=(0, 6))

        self.rows_container = tk.Frame(self.frame, bg="white")
        self.rows_container.pack(fill="x")

        for rule in config.rules:
            self._add_rule_row(rule)

        tk.Label(
            self.frame,
            text="Matched from highest Min % down. Leave status empty for icon-only.\n"
            "Use {rate} (e.g. 74) or {rate_exact} (e.g. 74.2) inside status text.",
            bg="white",
            fg=MUTED,
            font=(FONT, 8),
            justify="left",
        ).pack(anchor="w", pady=(8, 0))

    def _add_rule_row(self, rule: StatusRule) -> None:
        row_frame = tk.Frame(self.rows_container, bg="white")
        row_frame.pack(fill="x", pady=3)
        row_frame.columnconfigure(2, weight=1)

        min_val = int(rule.min_percent) if rule.min_percent.is_integer() else rule.min_percent
        min_var = tk.StringVar(value=str(min_val))
        emoji_var = tk.StringVar(value=rule.emoji)
        status_var = tk.StringVar(value=rule.status)
        max_str = (
            ""
            if rule.max_percent is None
            else str(int(rule.max_percent) if rule.max_percent.is_integer() else rule.max_percent)
        )

        min_spin = tk.Spinbox(
            row_frame,
            from_=0,
            to=100,
            width=5,
            textvariable=min_var,
            bg=CREAM,
            fg=INK,
            insertbackground=INK,
            selectbackground=YELLOW,
            selectforeground=INK,
            buttonbackground=YELLOW,
            font=(MONO, 10, "bold"),
            relief="flat",
            highlightbackground=INK,
            highlightcolor=INK,
            highlightthickness=2,
        )
        min_spin.grid(row=0, column=0, sticky="w", padx=(0, 6))

        emoji_entry = tk.Entry(
            row_frame,
            width=12,
            textvariable=emoji_var,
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
        emoji_entry.grid(row=0, column=1, sticky="ew", padx=(0, 6), ipady=3)

        status_entry = tk.Entry(
            row_frame,
            width=20,
            textvariable=status_var,
            bg=CREAM,
            fg=INK,
            insertbackground=INK,
            selectbackground=YELLOW,
            selectforeground=INK,
            font=(FONT, 9),
            relief="flat",
            highlightbackground=INK,
            highlightcolor=INK,
            highlightthickness=2,
        )
        status_entry.grid(row=0, column=2, sticky="ew", padx=(0, 6), ipady=3)

        row_record: dict[str, object] = {
            "frame": row_frame,
            "min_percent": min_var,
            "max_percent": max_str,
            "emoji": emoji_var,
            "status": status_var,
        }

        del_shadow, del_btn = make_inline_button(
            row_frame,
            "✕",
            lambda r=row_record: self._remove_row(r),
            CORAL,
            padx=6,
            pady=2,
        )
        del_shadow.grid(row=0, column=3, sticky="e")
        row_record["delete_button"] = del_btn

        self.rows.append(row_record)
        self._refresh_delete_buttons()

    def add_empty_row(self) -> None:
        self._add_rule_row(StatusRule(min_percent=50, emoji=":sparkles:", status=""))

    def _remove_row(self, row_record: dict[str, object]) -> None:
        if len(self.rows) <= 1:
            return
        frame = row_record["frame"]
        assert isinstance(frame, tk.Frame)
        frame.destroy()
        self.rows.remove(row_record)
        self._refresh_delete_buttons()

    def _refresh_delete_buttons(self) -> None:
        state = "disabled" if len(self.rows) <= 1 else "normal"
        for row in self.rows:
            btn = row["delete_button"]
            assert isinstance(btn, tk.Button)
            btn.config(state=state)

    def values(self) -> list[dict[str, str]]:
        result: list[dict[str, str]] = []
        for row in self.rows:
            min_var = row["min_percent"]
            emoji_var = row["emoji"]
            status_var = row["status"]
            assert isinstance(min_var, tk.StringVar)
            assert isinstance(emoji_var, tk.StringVar)
            assert isinstance(status_var, tk.StringVar)
            result.append(
                {
                    "min_percent": min_var.get(),
                    "max_percent": str(row["max_percent"]),
                    "emoji": emoji_var.get(),
                    "status": status_var.get(),
                }
            )
        return result
