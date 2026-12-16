"""Display saved UI settings without starting a desktop session."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

from slactive.config import ConfigError
from slactive.infrastructure.configuration import load_config, reset_config

app = typer.Typer(help="Inspect or reset saved UI settings.")


@app.command("show")
def show() -> None:
    """Show saved UI settings and activity percentage rules."""
    try:
        cfg = load_config()
    except (ConfigError, OSError, ValueError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc

    console = Console(emoji=False)
    settings_table = Table("Setting", "Value", title="Saved Slactive settings")
    token_state = (
        f"configured ({cfg.slack.token[:9]}...)"
        if len(cfg.slack.token) >= 9
        else ("configured" if cfg.slack.token else "not set (configure in UI)")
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


@app.command("reset")
def reset() -> None:
    """Reset saved UI settings back to defaults."""
    reset_config()
    typer.echo("Slactive settings reset to defaults.")
