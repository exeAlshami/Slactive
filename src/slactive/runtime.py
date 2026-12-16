"""Composition root: wire application core services to platform adapters."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from slactive.core.lifecycle import BackgroundService
from slactive.core.service import ActivityService
from slactive.infrastructure import process
from slactive.infrastructure.configuration import SettingsWatcher, load_config, save_config
from slactive.infrastructure.idle import create_idle_monitor
from slactive.infrastructure.slack import SlackClient


def start_service(dry_run: bool = False) -> str:
    config = load_config()
    if not dry_run and not config.slack.token:
        raise ValueError(
            "No Slack token configured. Open the Slactive UI (`slactive`), enter your "
            "User OAuth Token (xoxp-) on the SLACK tab, and click START."
        )
    return BackgroundService(process).start(dry_run=dry_run)


def stop_service() -> str:
    return BackgroundService(process).stop()


def service_status() -> str:
    return BackgroundService(process).status()


def create_tracker_service(dry_run: bool = False) -> ActivityService:
    watcher = SettingsWatcher()
    if not dry_run and not watcher.config.slack.token:
        raise ValueError(
            "No Slack token configured. Open the Slactive UI (`slactive`) to add your "
            "User OAuth Token (xoxp-), or run with --dry-run."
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
    dry_run: bool = False,
    ready: Callable[[], None] | None = None,
    on_service_created: Callable[[ActivityService], None] | None = None,
) -> None:
    service = create_tracker_service(dry_run=dry_run)
    if on_service_created is not None:
        on_service_created(service)
    try:
        service.run(ready=ready)
    finally:
        service.close()


def create_slack_client() -> tuple[Any, SlackClient]:
    config = load_config()
    return config, SlackClient(config.slack.token)


def create_settings_controller():
    from slactive.desktop.controller import SettingsController
    from slactive.infrastructure.launcher import command_launcher

    return SettingsController(
        load=load_config,
        save=save_config,
        start=start_service,
        stop=stop_service,
        status=service_status,
        test_auth=lambda token: SlackClient(token).test_auth(),
        launcher=command_launcher,
    )
