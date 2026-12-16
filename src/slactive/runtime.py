"""Composition root: wire application core services to platform adapters."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from slactive.core.lifecycle import BackgroundService
from slactive.core.service import ActivityService
from slactive.infrastructure import process
from slactive.infrastructure.configuration import ConfigWatcher, load_config, resolve_config_path
from slactive.infrastructure.idle import create_idle_monitor
from slactive.infrastructure.slack import SlackClient


def start_service(config_path: str | Path | None = None, dry_run: bool = False) -> str:
    resolved = resolve_config_path(config_path)
    config = load_config(resolved)
    if not dry_run and not config.slack.token:
        raise ValueError(
            "No Slack token configured. Set SLACK_USER_TOKEN in your environment or .env file, "
            "or pass --dry-run to test without Slack."
        )
    return BackgroundService(process).start(resolved, dry_run=dry_run)


def stop_service() -> str:
    return BackgroundService(process).stop()


def service_status() -> str:
    return BackgroundService(process).status()


def create_tracker_service(
    config_path: str | Path | None = None,
    dry_run: bool = False,
) -> ActivityService:
    watcher = ConfigWatcher(config_path)
    if not dry_run and not watcher.config.slack.token:
        raise ValueError(
            "No Slack token configured. Set SLACK_USER_TOKEN in your environment or .env file, "
            "or pass --dry-run to test without Slack."
        )
    monitor = create_idle_monitor()
    try:
        client = SlackClient(watcher.config.slack.token)
        return ActivityService(
            config_source=watcher,
            idle_monitor=monitor,
            status_updater=client,
            dry_run=dry_run,
        )
    except BaseException:
        monitor.close()
        raise


def run_tracker(
    config_path: str | Path | None = None,
    dry_run: bool = False,
    ready: Callable[[], None] | None = None,
    on_service_created: Callable[[ActivityService], None] | None = None,
) -> None:
    service = create_tracker_service(config_path=config_path, dry_run=dry_run)
    if on_service_created is not None:
        on_service_created(service)
    try:
        service.run(ready=ready)
    finally:
        service.close()


def create_slack_client(config_path: str | Path | None = None) -> tuple[Any, SlackClient]:
    config = load_config(config_path)
    return config, SlackClient(config.slack.token)


def create_settings_controller(config_path: str | Path | None = None):
    from slactive.desktop.controller import SettingsController
    from slactive.infrastructure.configuration import save_config
    from slactive.infrastructure.launcher import command_launcher

    resolved = resolve_config_path(config_path)
    return SettingsController(
        load=lambda: load_config(resolved),
        save=lambda cfg: save_config(cfg, resolved),
        start=lambda path: start_service(config_path=path),
        stop=stop_service,
        status=service_status,
        test_auth=lambda token: SlackClient(token).test_auth(),
        launcher=command_launcher,
        config_path=lambda: resolved,
    )
