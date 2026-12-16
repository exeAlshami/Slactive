"""Styled version dialog and project link (matching Niggler)."""

from __future__ import annotations

import tkinter as tk
import webbrowser
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from slactive.desktop.theme import CREAM, FONT, INK, MONO, MUTED, PURPLE
from slactive.desktop.widgets import make_card


def show_about(parent: tk.Misc, config_path: Path | None = None) -> None:
    try:
        current_version = version("slactive")
    except PackageNotFoundError:
        current_version = "Unknown (not installed)"

    dialog = tk.Toplevel(parent, class_="Slactive")
    dialog.withdraw()
    dialog.title("About Slactive")
    dialog.transient(parent)  # type: ignore[arg-type]
    dialog.resizable(False, False)
    cream, ink = CREAM, INK
    dialog.configure(bg=cream)

    panel = tk.Frame(dialog, bg=cream, padx=18, pady=16)
    panel.pack(fill="both", expand=True)

    tk.Label(
        panel,
        text="SLACTIVE",
        bg=cream,
        fg=ink,
        font=(FONT, 22, "bold"),
    ).pack(anchor="w", pady=(0, 14))

    card = make_card(panel)
    tk.Label(card, text="VERSION", bg="white", fg=ink, font=(FONT, 8, "bold")).pack(anchor="w")
    tk.Label(card, text=current_version, bg="white", fg=ink, font=(MONO, 11, "bold")).pack(
        anchor="w", pady=(5, 0)
    )
    if config_path is not None:
        tk.Label(card, text="CONFIG FILE", bg="white", fg=ink, font=(FONT, 8, "bold")).pack(
            anchor="w", pady=(10, 0)
        )
        tk.Label(
            card,
            text=str(config_path),
            bg="white",
            fg=MUTED,
            font=(MONO, 8),
            wraplength=340,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))

    actions = tk.Frame(panel, bg=cream)
    actions.pack(fill="x")
    actions.columnconfigure(0, weight=1)
    github_icon_path = Path(__file__).with_name("github.png")
    if github_icon_path.is_file():
        github_shadow = tk.Frame(actions, bg=ink)
        github_shadow.grid(row=0, column=1, sticky="e", pady=4)
        github_icon = tk.PhotoImage(master=dialog, file=str(github_icon_path))
        github_button = tk.Button(
            github_shadow,
            image=github_icon,
            command=lambda: webbrowser.open("https://github.com/exeAlshami/Slactive"),
            bg=PURPLE,
            activebackground=PURPLE,
            relief="flat",
            borderwidth=0,
            padx=8,
            pady=6,
            highlightbackground=ink,
            highlightcolor=ink,
            highlightthickness=2,
            cursor="hand2",
            takefocus=True,
        )
        github_button.image = github_icon  # type: ignore[attr-defined]
        github_button.pack(padx=(0, 3), pady=(0, 3))
        github_button.bind("<Return>", lambda _event: github_button.invoke())

    parent.update_idletasks()
    dialog.update_idletasks()
    width = max(380, parent.winfo_width(), dialog.winfo_reqwidth())
    height = dialog.winfo_reqheight()
    x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - height) // 2
    dialog.geometry(f"{width}x{height}{x:+d}{y:+d}")
    dialog.deiconify()
    dialog.update_idletasks()
    # Window decorations offset the content from the requested position.
    x -= dialog.winfo_rootx() - x
    y -= dialog.winfo_rooty() - y
    dialog.geometry(f"{width}x{height}{x:+d}{y:+d}")
