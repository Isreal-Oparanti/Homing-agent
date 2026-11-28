"""The limits the tools check before acting. See docs/05-verification.md#policy-verifypolicypy.

Each refusal raises GuardBlocked, which the caller traces as guard_blocked and never retries.
There is deliberately no function here for deleting a deadline: no such path exists.
"""

from __future__ import annotations

from pathlib import Path


class GuardBlocked(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def require_recipient(chat_id: str | int, student_id: str) -> None:
    if not student_id:
        raise GuardBlocked("No student Telegram id is set, so nobody can be messaged.")
    if str(chat_id) != str(student_id):
        raise GuardBlocked(f"Refused to message {chat_id}: Homing only messages the student.")


def require_inside(path: Path, root: Path) -> Path:
    resolved, base = path.resolve(), root.resolve()
    if resolved != base and base not in resolved.parents:
        raise GuardBlocked(f"Refused to write {path}: it's outside {root}.")
    return resolved


def require_setup_open(setup_finished: bool) -> None:
    if setup_finished:
        raise GuardBlocked("Setup is finished, so Homing doesn't ask the student questions any more.")


def require_under_cap(sent_today: int, cap: int) -> None:
    if sent_today >= cap:
        raise GuardBlocked(f"Today's alert cap ({cap}) is reached. The rest wait for the next brief.")
