"""Detached Linux background worker lifecycle and process control."""

from __future__ import annotations

import fcntl
import os
import select
import signal
import subprocess
import sys
import time
from pathlib import Path

from platformdirs import user_state_path


def service_path() -> Path:
    return user_state_path("slactive", appauthor=False) / "service.pid"


def log_path() -> Path:
    return service_path().with_suffix(".log")


def running_pid() -> int | None:
    path = service_path()
    try:
        with path.open() as state:
            try:
                fcntl.flock(state, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                pid = int(state.read().strip())
                command = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
                if b"slactive.infrastructure.worker" in command:
                    return pid
    except (OSError, ValueError):
        pass
    return None


def stop_service(pid: int) -> None:
    """Terminate even a paused worker and wait for its instance lock to release."""
    try:
        os.kill(pid, signal.SIGTERM)
        os.kill(pid, signal.SIGCONT)
    except ProcessLookupError:
        return
    for action in (None, signal.SIGKILL):
        if action is not None:
            try:
                os.kill(pid, action)
            except ProcessLookupError:
                return
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            if running_pid() != pid:
                try:
                    os.waitpid(pid, os.WNOHANG)
                except ChildProcessError:
                    pass
                return
            time.sleep(0.02)
    raise RuntimeError("Cannot stop the running Slactive service.")


def start_worker(config_path: Path, dry_run: bool = False) -> int:
    path = service_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    log_file = log_path()
    args = [sys.executable, "-m", "slactive.infrastructure.worker", "--config", str(config_path)]
    if dry_run:
        args.append("--dry-run")

    with log_file.open("a+") as errors:
        errors.seek(0, os.SEEK_END)
        startup_offset = errors.tell()
        process = subprocess.Popen(
            args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=errors,
            start_new_session=True,
        )
        ready = False
        try:
            assert process.stdout is not None
            readable, _, _ = select.select([process.stdout], [], [], 10)
            if readable and process.stdout.readline() == b"READY\n":
                ready = True
                return process.pid
            _stop_child(process)
            errors.seek(startup_offset)
            raise RuntimeError(errors.read().strip() or "Slactive startup timed out.")
        except BaseException:
            if not ready and process.poll() is None:
                _stop_child(process)
            raise
        finally:
            if process.stdout is not None:
                process.stdout.close()


def _stop_child(process: subprocess.Popen[bytes]) -> None:
    process.terminate()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
