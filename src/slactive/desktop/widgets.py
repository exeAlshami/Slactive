"""Reusable outlined widgets and shadowed cards."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable

from slactive.desktop.theme import FONT, INK


def make_button(
    parent: tk.Misc,
    text: str,
    command: Callable[[], None],
    color: str,
    row: int,
    column: int,
    *,
    padx_outer: tuple[int, int] | None = None,
) -> tk.Button:
    shadow = tk.Frame(parent, bg=INK)
    pad = padx_outer if padx_outer is not None else ((0, 8) if column == 0 else (0, 0))
    shadow.grid(row=row, column=column, sticky="ew", padx=pad, pady=4)
    button = tk.Button(
        shadow,
        text=text,
        command=command,
        bg=color,
        fg=INK,
        activebackground=color,
        activeforeground=INK,
        disabledforeground="#777777",
        font=(FONT, 9, "bold"),
        relief="flat",
        borderwidth=0,
        padx=10,
        pady=8,
        highlightbackground=INK,
        highlightcolor=INK,
        highlightthickness=2,
        cursor="hand2",
    )
    button.pack(fill="x", padx=(0, 3), pady=(0, 3))
    return button


def make_inline_button(
    parent: tk.Misc,
    text: str,
    command: Callable[[], None],
    color: str,
    *,
    padx: int = 8,
    pady: int = 4,
) -> tuple[tk.Frame, tk.Button]:
    shadow = tk.Frame(parent, bg=INK)
    button = tk.Button(
        shadow,
        text=text,
        command=command,
        bg=color,
        fg=INK,
        activebackground=color,
        activeforeground=INK,
        disabledforeground="#777777",
        font=(FONT, 8, "bold"),
        relief="flat",
        borderwidth=0,
        padx=padx,
        pady=pady,
        highlightbackground=INK,
        highlightcolor=INK,
        highlightthickness=2,
        cursor="hand2",
    )
    button.pack(padx=(0, 2), pady=(0, 2))
    return shadow, button


def make_card(parent: tk.Misc, *, tabbed: bool = False, pady: int = 12) -> tk.Frame:
    shadow = tk.Frame(parent, bg=INK)
    shadow.pack(fill="x", pady=(0, 14))
    outline = tk.Frame(shadow, bg=INK)
    outline.pack(fill="x", padx=(0, 4), pady=(0, 4))
    card = tk.Frame(outline, bg="white", padx=12, pady=pady)
    card.pack(fill="x", padx=2, pady=(0, 2) if tabbed else 2)
    return card
