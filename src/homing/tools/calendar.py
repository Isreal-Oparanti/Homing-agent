"""The calendar: .homing/calendar.ics, rewritten from the deadlines table.

The student imports or subscribes to the file in any calendar app. Nothing is ever
removed because of a claim: a disputed deadline stays at its planning date marked
TENTATIVE, and a cancelled one stays, marked CANCELLED.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from homing.store.repo import Store
from homing.verify.policy import require_inside

_STATUS = {"settled": "CONFIRMED", "disputed": "TENTATIVE", "cancelled": "CANCELLED", "past": "CONFIRMED"}


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> str:
    """iCalendar lines are at most 75 bytes; longer ones continue on lines starting with a space."""
    data = line.encode("utf-8")
    if len(data) <= 75:
        return line
    parts, current = [], b""
    for char in line:
        encoded = char.encode("utf-8")
        if len(current) + len(encoded) > (75 if not parts else 74):
            parts.append(current.decode("utf-8"))
            current = b""
        current += encoded
    parts.append(current.decode("utf-8"))
    return "\r\n ".join(parts)


def _stamp(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


class Calendar:
    def __init__(self, path: Path, home: Path, store: Store) -> None:
        self.path = require_inside(path, home)
        self.store = store

    def write(self) -> int:
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Homing//Course deadlines//EN",
            "CALSCALE:GREGORIAN",
            "X-WR-CALNAME:Homing deadlines",
        ]
        now = _stamp(datetime.now(UTC))
        events = 0
        for deadline in self.store.all_deadlines():
            if not deadline["planning_due_at"]:
                continue
            due = datetime.fromisoformat(deadline["planning_due_at"].replace("Z", "+00:00"))
            title = f"{deadline['course']} {deadline['item']}"
            if deadline["status"] == "disputed":
                title += " (date disputed)"
            elif deadline["status"] == "cancelled":
                title += " (cancelled)"
            evidence = [
                f"{c['due_text'] or 'no date'}: \u201c{c['quote']}\u201d ({c['sender'] or 'unknown'}, weight {int(c['weight'])})"
                for c in self.store.claims_for(deadline["id"])
            ]
            lines += [
                "BEGIN:VEVENT",
                f"UID:homing-deadline-{deadline['id']}@homing.local",
                f"DTSTAMP:{now}",
                f"DTSTART:{_stamp(due - timedelta(minutes=30))}",
                f"DTEND:{_stamp(due)}",
                f"SUMMARY:{_escape(title)}",
                f"DESCRIPTION:{_escape('Status: ' + deadline['status'] + chr(10) + chr(10).join(evidence))}",
                f"STATUS:{_STATUS.get(deadline['status'], 'TENTATIVE')}",
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                f"DESCRIPTION:{_escape(title)} is due tomorrow",
                "TRIGGER:-P1D",
                "END:VALARM",
                "END:VEVENT",
            ]
            events += 1
        lines.append("END:VCALENDAR")
        body = "\r\n".join(_fold(line) for line in lines) + "\r\n"
        temporary = self.path.with_suffix(".ics.tmp")
        temporary.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_text(body, encoding="utf-8", newline="")
        os.replace(temporary, self.path)
        return events
