"""The kill switch. One action stops everything: the run cancels its tasks, it doesn't finish them.

`homing stop` writes .homing/STOP. A running agent sees it within half a second.
A new run refuses to start while the file exists, until `homing stop --clear`.
"""

from __future__ import annotations

import asyncio
from pathlib import Path


class StopActive(Exception):
    """A run was asked to start while the kill switch is on."""


def request_stop(stop_file: Path, reason: str = "homing stop") -> None:
    stop_file.parent.mkdir(parents=True, exist_ok=True)
    stop_file.write_text(reason, encoding="utf-8")


def clear_stop(stop_file: Path) -> bool:
    if stop_file.exists():
        stop_file.unlink()
        return True
    return False


def ensure_not_stopped(stop_file: Path) -> None:
    if stop_file.exists():
        raise StopActive(
            f"The kill switch is on ({stop_file}). Run `homing stop --clear` to allow runs again."
        )


async def wait_for_stop(stop_file: Path, interval: float = 0.5) -> str:
    """Returns the stop reason as soon as the file appears."""
    while not stop_file.exists():
        await asyncio.sleep(interval)
    try:
        return stop_file.read_text(encoding="utf-8").strip() or "stop requested"
    except OSError:
        return "stop requested"
