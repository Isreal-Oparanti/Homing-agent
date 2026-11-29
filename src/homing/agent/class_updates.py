"""Class updates: a venue, time, cancellation or "no lecture today", told at the right time, checked at the source.

See docs/steps/19-class-updates.md. A message the sorter labels `class_update` (and code has
checked) is kept with its course. Then:
- **at the right time:** if that course's next class on the timetable starts within
  ALERT_WITHIN, the student is told now; otherwise it goes into that class's before-class brief;
- **checked at the source:** the alert quotes the message, says who sent it and how they'd
  know, and says plainly whether a rep or the official group stands behind it;
- **with its context:** what others already said about that class is shown with it, so the
  student doesn't have to scroll back and ask.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta, tzinfo

from homing.agent.setup import WEEKDAYS
from homing.records import Message, Sorting
from homing.store.repo import Store
from homing.verify.labels import CheckedSorting
from homing.verify.people import People

ALERT_WITHIN = timedelta(hours=36)  # a class this soon can't wait for its brief
CONTEXT_WINDOW = timedelta(days=3)  # earlier updates about the same course shown with a new one


@dataclass(frozen=True)
class ClassUpdate:
    course: str
    message: Message
    quote: str
    official: bool  # a rep, or posted in the official group
    lesson: dict | None  # the class it affects, from the timetable
    starts: datetime | None
    earlier: list  # earlier updates about the course, for context
    alert_now: bool


_ABOUT_A_CLASS = re.compile(r"\b(class(es)?|lecture|lab|venue|hall|room|lt\d*|holds?|holding)\b", re.IGNORECASE)


def about_a_class(text: str, item: str) -> bool:
    """A "change" that names no kind of work (item 'deadline') but talks about a class, lecture or
    venue is a class update. Routed here by code, so "class moved to Lab 4" never becomes a deadline."""
    return item == "deadline" and bool(_ABOUT_A_CLASS.search(text))


def next_class(timetable: list[dict], course: str, after: datetime, tz: tzinfo) -> tuple[dict, datetime] | None:
    """The next class of this course on the timetable, starting after `after`, within a week."""
    local = after.astimezone(tz)
    for offset in range(8):
        day = (local + timedelta(days=offset)).date()
        for lesson in sorted((c for c in timetable if c["course"] == course and c["day"] == WEEKDAYS[day.weekday()]),
                             key=lambda c: c["start"]):
            hour, minute = (int(x) for x in lesson["start"].split(":"))
            start = datetime.combine(day, time(hour, minute), tzinfo=tz)
            if start > after:
                return lesson, start
    return None


def consider(store: Store, message: Message, sorting: Sorting, checked: CheckedSorting, tz: tzinfo,
             now: datetime) -> ClassUpdate | None:
    """Keep a checked class update, and decide whether it can't wait. None if it isn't one."""
    if not checked.verified or sorting.kind != "class_update" or not checked.course:
        return None
    course = checked.course
    timetable = store.get_profile("timetable", [])
    since = since_last_class(timetable, course, message.sent_at, tz)
    earlier = store.class_updates_for(course, since, before=message.sent_at)
    store.add_detail(course=course, message_id=message.id, quote=checked.quote, summary="class_update")
    people = People.of(store.get_profile("reps", []), store.get_profile("trusted", []))
    officials = set(store.get_profile("official_channels", []))
    official = message.channel in officials or people.is_rep(message.sender)
    found = next_class(timetable, course, message.sent_at, tz)
    lesson, starts = found if found else (None, None)
    soon = starts is not None and starts - now <= ALERT_WITHIN and starts > now
    fresh = now - message.sent_at <= timedelta(hours=12)  # a replay of old chats doesn't alert about the past
    # Five classmates repeating one rumour is one alert, not five. A rep's word always alerts.
    repeat = not official and any(row["channel"] not in officials and not people.is_rep(row["sender"]) for row in earlier)
    return ClassUpdate(course, message, checked.quote, official, lesson, starts, earlier,
                       alert_now=soon and fresh and not repeat)


def since_last_class(timetable: list[dict], course: str, before: datetime, tz: tzinfo) -> datetime:
    """When this course's previous session ended, before `before` (or CONTEXT_WINDOW ago if none
    is on the timetable). Updates from before then were about an earlier class."""
    local = before.astimezone(tz)
    latest = None
    for offset in range(8):
        day = (local - timedelta(days=offset)).date()
        for lesson in (c for c in timetable if c["course"] == course and c["day"] == WEEKDAYS[day.weekday()]):
            hour, minute = (int(x) for x in lesson["end"].split(":"))
            end = datetime.combine(day, time(hour, minute), tzinfo=tz)
            if end <= before and (latest is None or end > latest):
                latest = end
    return latest if latest is not None else before - CONTEXT_WINDOW
