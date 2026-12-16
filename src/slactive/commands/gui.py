"""Open the optional desktop configuration UI."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer


def open_window(config_path: Path | None = None) -> None:
    try:
        import tkinter as tk

        from slactive.desktop.settings import ConfigWindow
    except ImportError as exc:
        raise RuntimeError("Tk is unavailable. Install python3-tk.") from exc
    try:
        ConfigWindow(config_path=config_path).run()
    except tk.TclError as exc:
        raise RuntimeError("Cannot open the desktop display. Run in a desktop session.") from exc


def gui(
    config: Optional[Path] = typer.Option(
        None, "-c", "--config", help="Path to config.yaml or config.json."
    ),
) -> None:
    """Configure rules, Slack token, and start/stop Slactive in a desktop window."""
    try:
        open_window(config_path=config)
    except RuntimeError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
