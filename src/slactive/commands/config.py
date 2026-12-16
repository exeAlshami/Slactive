"""Inspect, validate, and initialize Slactive configuration."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from slactive.config import ConfigError
from slactive.infrastructure.configuration import (
    load_config,
    resolve_config_path,
    write_starter_config,
)

app = typer.Typer(help="Inspect, validate, and initialize Slactive settings.")


@app.command("show")
def show(
    config: Optional[Path] = typer.Option(
        None, "-c", "--config", help="Path to config.yaml or config.json."
    ),
) -> None:
    """Display active Slactive settings and percentage-tier rules."""
    resolved = resolve_config_path(config)
    try:
        cfg = load_config(resolved)
    except (ConfigError, OSError, ValueError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc

    console = Console(emoji=False)
    settings_table = Table("Setting", "Value", title=f"Slactive settings ({resolved})")
    token_state = (
        f"configured ({cfg.slack.token[:9]}...)"
        if len(cfg.slack.token) >= 9
        else ("configured" if cfg.slack.token else "MISSING (set SLACK_USER_TOKEN)")
    )
    exp_label = (
        f"{cfg.slack.status_expiration_minutes}m"
        if cfg.slack.status_expiration_minutes > 0
        else "never"
    )
    settings_table.add_row("mode", cfg.tracking.mode)
    settings_table.add_row("window minutes", str(cfg.tracking.window_minutes))
    if cfg.tracking.mode == "rolling":
        settings_table.add_row("update interval minutes", str(cfg.tracking.update_interval_minutes))
    settings_table.add_row("sample interval seconds", str(cfg.tracking.sample_interval_seconds))
    settings_table.add_row("config reload seconds", str(cfg.tracking.config_reload_seconds))
    settings_table.add_row("slack token", token_state)
    settings_table.add_row("status expiration", exp_label)
    console.print(settings_table)

    rules_table = Table("Range", "Emoji", "Status Preview (at min%)", title="Activity Rules")
    prev_min: float | None = None
    for rule in cfg.rules:
        if rule.max_percent is not None:
            upper = f"{rule.max_percent:g}%"
        elif prev_min is not None:
            upper = f"<{prev_min:g}%"
        else:
            upper = "100%"
        range_str = f"{rule.min_percent:g}% - {upper}"
        preview = rule.render_status(rule.min_percent) or "(icon only)"
        emoji_label = rule.emoji or "(clear status)"
        rules_table.add_row(range_str, emoji_label, preview)
        prev_min = rule.min_percent
    console.print(rules_table)

    warnings = cfg.coverage_warnings()
    if warnings:
        console.print("\n[yellow]Warnings:[/yellow]")
        for warning in warnings:
            console.print(f"  - {warning}")


@app.command("validate")
def validate(
    config: Optional[Path] = typer.Option(
        None, "-c", "--config", help="Path to config.yaml or config.json."
    ),
) -> None:
    """Validate configuration syntax, ranges, and percentage coverage."""
    show(config=config)


@app.command("init")
def init(
    output: Optional[Path] = typer.Option(
        None,
        "-o",
        "--output",
        help="Destination path (defaults to user config directory).",
    ),
    force: bool = typer.Option(False, "--force", help="Overwrite existing config file."),
) -> None:
    """Write a starter config.yaml file."""
    try:
        written = write_starter_config(path=output, force=force)
    except (ConfigError, OSError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
    typer.echo(f"Created starter config at: {written}")


@app.command("path")
def path(
    config: Optional[Path] = typer.Option(
        None, "-c", "--config", help="Path to resolve explicitly."
    ),
) -> None:
    """Print the resolved configuration file path."""
    typer.echo(str(resolve_config_path(config)))
