"""Diagnostic commands for testing idle tracking and Slack connectivity."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

import typer

from slactive.config import ConfigError
from slactive.core.ports import IdleReadError, StatusUpdateError
from slactive.infrastructure.idle import create_idle_monitor
from slactive.runtime import create_slack_client


def test_idle(
    seconds: int = typer.Option(
        10, "-s", "--seconds", min=1, help="Number of seconds to sample mouse/keyboard idle state."
    ),
) -> None:
    """Live test mouse/keyboard idle detection on this machine."""
    try:
        monitor = create_idle_monitor()
    except IdleReadError as exc:
        typer.echo(f"Idle monitor error: {exc}", err=True)
        raise typer.Exit(1) from exc

    typer.echo(
        f"Testing idle monitor ({monitor.name}) for {seconds}s — move mouse or type to test..."
    )
    active_count = 0
    try:
        for i in range(1, seconds + 1):
            time.sleep(1.0)
            idle_ms = monitor.get_idle_ms()
            is_active = idle_ms < 1000
            if is_active:
                active_count += 1
            state = "ACTIVE  " if is_active else "INACTIVE"
            rate = (active_count / i) * 100.0
            typer.echo(
                f"  [{i:2d}/{seconds}] {state} | idle={idle_ms:5d} ms | running rate={rate:5.1f}%"
            )
    finally:
        monitor.close()


def test_slack(
    config: Optional[Path] = typer.Option(
        None, "-c", "--config", help="Path to config.yaml or config.json."
    ),
    rate: float = typer.Option(
        75.0,
        "--rate",
        min=0.0,
        max=100.0,
        help="Simulated activity percentage to match against your rules.",
    ),
    apply: bool = typer.Option(
        False, "--apply", help="Actually update your Slack status with the matched rule."
    ),
) -> None:
    """Verify Slack authentication and preview (or apply) a rule match."""
    try:
        cfg, client = create_slack_client(config)
        auth = client.test_auth()
    except (ConfigError, StatusUpdateError, OSError, ValueError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc

    typer.echo(
        f"Slack auth OK! Workspace: {auth.get('team')} | User: {auth.get('user')} "
        f"(ID: {auth.get('user_id')})"
    )

    rule = cfg.match_rule(rate)
    if rule is None:
        typer.echo(f"No rule matches rate={rate:.1f}%.")
        return

    emoji = rule.emoji
    status_text = rule.render_status(rate)
    typer.echo(
        f"Matched rule for {rate:.1f}% -> emoji={emoji!r}, status={status_text!r}, "
        f"expiration={cfg.slack.status_expiration_minutes}m"
    )

    if apply:
        try:
            client.set_status(
                emoji=emoji,
                text=status_text,
                expiration_minutes=cfg.slack.status_expiration_minutes,
            )
        except StatusUpdateError as exc:
            typer.echo(f"Failed to update Slack status: {exc}", err=True)
            raise typer.Exit(1) from exc
        typer.echo("Slack status updated successfully!")
    else:
        typer.echo("Pass --apply to actually push this status to Slack.")
