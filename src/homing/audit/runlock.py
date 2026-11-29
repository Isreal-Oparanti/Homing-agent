"""One live run at a time. See docs/11-student-journeys.md (E1).

Two copies of `homing run` on one bot fight over Telegram: each update goes to only one of
them, so a message can land in a copy with old code, or in one that's being stopped. It
happened twice in the live test on 29 Nov. A run takes an operating-system lock on
`.homing/run.lock` for as long as it lives; a second run can't take it and refuses at once.
The OS drops the lock when the process ends, so a crash never leaves a stale lock behind.
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path


class AlreadyRunning(Exception):
    """Another live run holds the lock."""


class RunLock:
    def __init__(self, home: Path) -> None:
        self.path = home / "run.lock"
        self.info = home / "run.info"  # who holds it, readable while the lock is held
        self._file = None

    def acquire(self, started: datetime) -> "RunLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(self.path, "a+b")  # noqa: SIM115 - held open for the life of the run
        try:
            _lock(handle)
        except OSError:
            handle.close()
            held = self.info.read_text(encoding="utf-8").strip() if self.info.exists() else "another run"
            raise AlreadyRunning(
                f"Homing is already running ({held}). Stop it first with `homing stop`, "
                "then `homing stop --clear`, then start it again."
            ) from None
        self._file = handle
        self.info.write_text(f"started {started:%a %d %b %H:%M}, process {os.getpid()}", encoding="utf-8")
        return self

    def release(self) -> None:
        if self._file is None:
            return
        try:
            _unlock(self._file)
        finally:
            self._file.close()
            self._file = None
            self.info.unlink(missing_ok=True)


if os.name == "nt":
    import msvcrt

    def _lock(handle) -> None:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)

    def _unlock(handle) -> None:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _lock(handle) -> None:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _unlock(handle) -> None:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
