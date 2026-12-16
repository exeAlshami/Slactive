"""Application policy for starting, replacing, inspecting, and stopping the worker."""

from __future__ import annotations

from pathlib import Path

from slactive.core.ports import ProcessController


class BackgroundService:
    def __init__(self, processes: ProcessController) -> None:
        self.processes = processes

    def start(self, config_path: Path, dry_run: bool = False) -> str:
        pid = self.processes.running_pid()
        if pid is not None:
            self.processes.stop_service(pid)
        pid = self.processes.start_worker(config_path, dry_run=dry_run)
        mode_note = " [dry-run]" if dry_run else ""
        return f"Slactive started in the background{mode_note} (PID {pid})."

    def stop(self) -> str:
        pid = self.processes.running_pid()
        if pid is None:
            return "Slactive is already stopped."
        self.processes.stop_service(pid)
        return "Slactive stopped."

    def status(self) -> str:
        pid = self.processes.running_pid()
        if pid is None:
            return "Slactive is stopped."
        return f"Slactive is running (PID {pid}, log: {self.processes.log_path()})."
