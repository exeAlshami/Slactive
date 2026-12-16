"""User-facing background service and foreground runner commands."""

from __future__ import annotations

import logging
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path
from typing import Optional

import typer

from slactive.config import ConfigError
from slactive.core.ports import IdleReadError
from slactive.infrastructure.configuration import resolve_config_path
from slactive.runtime import run_tracker, service_status, start_service, stop_service


def start(
    config: Optional[Path] = typer.Option(
        None, "-c", "--config", help="Path to config.yaml or config.json."
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Track activity and log matches without calling Slack."
    ),
) -> None:
    """Start Slactive in the background, replacing any existing worker."""
    try:
        typer.echo(start_service(config_path=config, dry_run=dry_run))
    except (ConfigError, IdleReadError, OSError, RuntimeError, ValueError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc


def stop() -> None:
    """Stop the detached background Slactive worker."""
    try:
        typer.echo(stop_service())
    except (OSError, RuntimeError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc


def status() -> None:
    """Show whether the background Slactive worker is running."""
    typer.echo(service_status())


def run(
    config: Optional[Path] = typer.Option(
        None, "-c", "--config", help="Path to config.yaml or config.json."
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Track activity and log matches without calling Slack."
    ),
    verbose: bool = typer.Option(False, "-v", "--verbose", help="Enable debug logging."),
) -> None:
    """Run Slactive in the foreground (useful for testing or systemd)."""
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    active_service: list[object] = []

    def _handle_signal(signum: int, _frame: object) -> None:
        sig_name = signal.Signals(signum).name
        logging.getLogger(__name__).info("Received %s — shutting down gracefully...", sig_name)
        for svc in active_service:
            svc.stop()  # type: ignore[attr-defined]

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _handle_signal)
        except ValueError:
            pass

    try:
        run_tracker(
            config_path=config,
            dry_run=dry_run,
            on_service_created=active_service.append,
        )
    except (ConfigError, IdleReadError, OSError, RuntimeError, ValueError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc


def install_service(
    config: Optional[Path] = typer.Option(
        None, "-c", "--config", help="Path to config.yaml or config.json."
    ),
    print_only: bool = typer.Option(
        False, "--print-only", help="Print the systemd unit file without installing it."
    ),
) -> None:
    """Generate/install a Linux systemd --user service to run Slactive on login."""
    if not sys.platform.startswith("linux"):
        typer.echo("systemd user service installation is only supported on Linux.", err=True)
        raise typer.Exit(1)

    config_path = resolve_config_path(config)
    if not config_path.is_file():
        typer.echo(f"Config file not found: {config_path}", err=True)
        raise typer.Exit(1)

    exe = shutil.which("slactive") or f"{sys.executable} -m slactive"
    display = os.environ.get("DISPLAY", ":0")
    xauthority = os.environ.get("XAUTHORITY", "")
    env_lines = [f"Environment=DISPLAY={display}"]
    if xauthority:
        env_lines.append(f"Environment=XAUTHORITY={xauthority}")

    unit_text = (
        "[Unit]\n"
        "Description=Slactive - Hubstaff-style Slack status updater\n"
        "After=graphical-session.target network-online.target\n"
        "Wants=network-online.target\n\n"
        "[Service]\n"
        "Type=simple\n"
        f"WorkingDirectory={config_path.parent}\n"
        + "\n".join(env_lines)
        + "\n"
        f"ExecStart={exe} run --config {config_path}\n"
        "Restart=on-failure\n"
        "RestartSec=10\n\n"
        "[Install]\n"
        "WantedBy=default.target\n"
    )

    if print_only:
        typer.echo(unit_text)
        return

    service_dir = Path.home() / ".config" / "systemd" / "user"
    service_dir.mkdir(parents=True, exist_ok=True)
    service_file = service_dir / "slactive.service"
    service_file.write_text(unit_text, encoding="utf-8")
    typer.echo(f"Wrote systemd user service: {service_file}")

    if shutil.which("systemctl"):
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
        typer.echo("Run the following to enable and start Slactive on login:")
        typer.echo("  systemctl --user enable --now slactive.service")
        typer.echo("  journalctl --user -u slactive.service -f")
