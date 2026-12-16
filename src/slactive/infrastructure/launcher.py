"""Resolve the installed CLI or the current Python executable."""

from __future__ import annotations

import shutil
import sys


def command_launcher() -> list[str]:
    executable = shutil.which("slactive")
    return [executable] if executable else [sys.executable, "-m", "slactive"]
