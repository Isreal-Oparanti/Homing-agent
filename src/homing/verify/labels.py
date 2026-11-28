"""Check one sorting against its message. Models propose, code decides (ADR 0003).

A sorting is dropped, with the reason, if the model skipped the message or its quote
isn't in the message. A due date that isn't in the message, or can't be read, is set
aside, but the label stays: the claim keeps its words and just can't move the calendar.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, tzinfo

from homing.records import Message, Sorting
from homing.verify.dates import parse_due
from homing.verify.quotes import contains, find_quote, mentions_course, message_lines


@dataclass(frozen=True)
class CheckedSorting:
    sorting: Sorting
    verified: bool
    dropped_reason: str = ""
    quote: str = ""
    course: str = ""
    due_at: datetime | None = None
    due_has_time: bool = False
    notes: list[str] = field(default_factory=list)


def check_sorting(
    sorting: Sorting, message: Message, *, tz: tzinfo, known_courses: frozenset[str] = frozenset()
) -> CheckedSorting:
    if sorting.missing:
        return CheckedSorting(sorting, False, "the model skipped this message")
    if sorting.kind == "noise":
        return CheckedSorting(sorting, True)

    quote = find_quote(sorting.quote, message)
    if quote is None:
        reason = "no quote given" if not sorting.quote.strip() else "quote not found in the message"
        return CheckedSorting(sorting, False, reason)

    shown = message_lines(message)
    notes: list[str] = []
    course = ""
    if sorting.course:
        if sorting.course in known_courses or mentions_course(shown, sorting.course):
            course = sorting.course
        else:
            notes.append(f"course {sorting.course} isn't named in the message and isn't known")

    due_at, has_time = None, False
    if sorting.due_text.strip():
        if not contains(shown, sorting.due_text):
            notes.append("due words aren't in the message")
        else:
            parsed = parse_due(sorting.due_text, message.sent_at, tz)
            if parsed is None:
                notes.append("due words couldn't be read as a date")
            else:
                due_at, has_time = parsed.when, parsed.has_time
    return CheckedSorting(sorting, True, "", quote, course, due_at, has_time, notes)
