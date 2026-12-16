"""Small interfaces implemented by platform adapters and test doubles."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol

from slactive.config import AppConfig


class IdleReadError(RuntimeError):
    """Raised when the platform idle monitor cannot read input idle time."""


class StatusUpdateError(RuntimeError):
    """Raised when the remote status provider rejects or fails an update."""

    def __init__(self, message: str, error_code: str | None = None) -> None:
        super().__init__(message)
        self.error_code = error_code


class IdleMonitor(Protocol):
    name: str

    def get_idle_ms(self) -> int: ...

    def close(self) -> None: ...


class StatusUpdater(Protocol):
    def update_token(self, token: str) -> None: ...

    def test_auth(self) -> dict[str, Any]: ...

    def set_status(
        self,
        emoji: str,
        text: str = "",
        expiration_minutes: int = 0,
    ) -> dict[str, Any]: ...


class ConfigSource(Protocol):
    @property
    def path(self) -> Path: ...

    @property
    def config(self) -> AppConfig: ...

    def check_reload(self) -> tuple[bool, AppConfig, str | None]: ...


class ProcessController(Protocol):
    def running_pid(self) -> int | None: ...

    def start_worker(self, config_path: Path, dry_run: bool = False) -> int: ...

    def stop_service(self, pid: int) -> None: ...

    def log_path(self) -> Path: ...
