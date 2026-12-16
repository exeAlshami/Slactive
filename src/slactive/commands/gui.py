"""Open the desktop configuration UI."""

from __future__ import annotations

import typer


def open_window() -> None:
    try:
        import tkinter as tk

        from slactive.desktop.settings import ConfigWindow
    except ImportError as exc:
        raise RuntimeError("Tk is unavailable. Install python3-tk.") from exc
    try:
        ConfigWindow().run()
    except tk.TclError as exc:
        raise RuntimeError("Cannot open the desktop display. Run in a desktop session.") from exc


def gui() -> None:
    """Configure rules, Slack token, and start/stop Slactive in a desktop window."""
    try:
        open_window()
    except RuntimeError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
