"""Typer CLI entry point for Slactive."""

from __future__ import annotations

import typer

from slactive import __version__
from slactive.commands.config import app as config_app
from slactive.commands.diagnostics import test_idle, test_slack
from slactive.commands.gui import gui
from slactive.commands.service import install_service, run, start, status, stop

app = typer.Typer(
    help="Hubstaff-style activity tracker that automatically updates your Slack status icon.",
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"slactive {__version__}")
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def callback(
    ctx: typer.Context,
    version: bool = typer.Option(
        False,
        "--version",
        callback=_version_callback,
        is_eager=True,
        help="Show Slactive version and exit.",
    ),
) -> None:
    """Open settings UI, or use start/stop/run to control the activity tracker."""
    if ctx.invoked_subcommand is None:
        gui(config=None)


app.command("ui")(gui)
app.command("start")(start)
app.command("stop")(stop)
app.command("status")(status)
app.command("run")(run)
app.command("test-idle")(test_idle)
app.command("test-slack")(test_slack)
app.command("install-service")(install_service)
app.add_typer(config_app, name="config")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
