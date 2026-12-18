"""Cooperative worker shutdown via a launcher-owned flag file.

The launcher creates ``<repo>/runtime/shutdown.flag`` before asking workers to
stop. Workers finish the current committed cycle, then exit their loop without
starting a new one. The launcher waits briefly and only force-kills as a
fallback. This keeps normal cycles atomic and avoids half-completed rows.
"""

from __future__ import annotations

from pathlib import Path

FLAG = Path(__file__).resolve().parents[2] / "runtime" / "shutdown.flag"


def shutdown_requested() -> bool:
    return FLAG.exists()


def request_shutdown() -> None:
    FLAG.parent.mkdir(parents=True, exist_ok=True)
    FLAG.write_text("stop\n", encoding="utf-8")


def clear_shutdown_flag() -> None:
    try:
        FLAG.unlink()
    except FileNotFoundError:
        pass


def sleep_until_stop(seconds: float) -> bool:
    """Sleep for up to ``seconds``, waking immediately on a shutdown flag."""
    import time

    deadline = time.monotonic() + max(0.0, seconds)
    while not shutdown_requested():
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        time.sleep(min(1.0, remaining))
    return True
