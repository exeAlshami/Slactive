"""Internal detached background worker launched by `slactive start`."""

from __future__ import annotations

import argparse
import fcntl
import logging
import os
import signal
from pathlib import Path

from slactive.infrastructure.process import service_path
from slactive.runtime import run_tracker


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    path = service_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open("a+") as state:
        try:
            fcntl.flock(state, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.exit(1, "Slactive is already running.\n")
        state.seek(0)
        state.truncate()
        state.write(str(os.getpid()))
        state.flush()

        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s",
        )

        stop_holder: list[object] = []

        def shutdown(signum: int, _frame: object) -> None:
            for service in stop_holder:
                service.stop()  # type: ignore[attr-defined]
            raise SystemExit(0)

        signal.signal(signal.SIGINT, shutdown)
        signal.signal(signal.SIGTERM, shutdown)

        try:
            run_tracker(
                config_path=Path(args.config),
                dry_run=args.dry_run,
                ready=lambda: print("READY", flush=True),
                on_service_created=stop_holder.append,
            )
        except SystemExit:
            raise
        except Exception:
            logging.exception("Slactive worker failed")
            raise SystemExit(1) from None


if __name__ == "__main__":
    main()
