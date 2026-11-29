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
    matches_timetable: bool = False  # it only repeats what the timetable says: not news


# The timetable is itself a source (the rep sets it). A class update is news only when it
# differs from it: a change word, or a venue or time that isn't the timetable's.
_CHANGE = re.compile(
    r"\b(mov(?:ed|ing|e)|chang(?:ed|e|ing)|shift(?:ed)?|relocat\w*|instead|new (?:venue|time)|not (?:hold|holding|come|coming)|"
    r"won'?t (?:hold|come)|no (?:class|lecture|lab|lectures)|cancel+(?:ed|led)?|postpon\w*|resched\w*|suspend\w*|"
    r"brought forward|online|virtual|zoom|google meet|absent|not around|isn'?t coming)\b",
    re.IGNORECASE,
)
_NO_CLASS = re.compile(r"\bno\b[^.\n]{0,20}?\b(?:class|classes|lecture|lectures|lab|tutorial)\b", re.IGNORECASE)
_VENUE = re.compile(r"\b(?:hall|lab|lt|room|theatre|theater|auditorium|hslt|class ?room)\s*[a-z]?\d*[a-z]?\b", re.IGNORECASE)
_TIME = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b|\b(\d{1,2}):(\d{2})\b", re.IGNORECASE)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def differs_from_timetable(text: str, lesson: dict | None) -> bool:
    """Does the message say something the timetable doesn't? A change word ("moved", "won't hold",
    "online"), or a venue or start time other than the timetable's. With no class on the timetable
    to compare against, anything said about a class counts as news."""
    if lesson is None or _CHANGE.search(text) or _NO_CLASS.search(text):
        return True
    venue = _norm(lesson.get("venue", ""))
    for match in _VENUE.finditer(text):
        said = _norm(match.group(0))
        if said and said not in venue and venue not in said:
            return True
    start_h, start_m = (int(x) for x in lesson["start"].split(":"))
    for match in _TIME.finditer(text):
        if match.group(1):
            hour, minute = int(match.group(1)) % 12 + (12 if match.group(3).lower() == "pm" else 0), int(match.group(2) or 0)
        else:
            hour, minute = int(match.group(4)), int(match.group(5))
        if (hour, minute) != (start_h, start_m):
            return True
    return False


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
    if not checked.verified or sorting.kind != "class_update":
        return None
    if not checked.course:
        # "Class moved to Lab 4": guessing the course could send the student to the wrong room, so
        # it's never an alert. It's kept, and the morning brief shows it as unplaced (B9).
        store.add_detail(course="", message_id=message.id, quote=checked.quote, summary="class_update")
        return None
    course = checked.course
    timetable = store.get_profile("timetable", [])
    found = next_class(timetable, course, message.sent_at, tz)
    lesson, starts = found if found else (None, None)
    people = People.of(store.get_profile("reps", []), store.get_profile("trusted", []))
    officials = set(store.get_profile("official_channels", []))
    official = message.channel in officials or people.is_rep(message.sender)
    if not differs_from_timetable(f"{checked.quote}\n{message.text}", lesson):
        # "Your CSC 505 class is tomorrow at 10am" repeats the timetable, which the rep set: not news.
        return ClassUpdate(course, message, checked.quote, official, lesson, starts, [], alert_now=False,
                           matches_timetable=True)
    since = since_last_class(timetable, course, message.sent_at, tz)
    earlier = news_since(store, course, since, lesson, before=message.sent_at)
    store.add_detail(course=course, message_id=message.id, quote=checked.quote, summary="class_update")
    soon = starts is not None and starts - now <= ALERT_WITHIN and starts > now
    fresh = now - message.sent_at <= timedelta(hours=12)  # a replay of old chats doesn't alert about the past
    # Five classmates repeating one rumour is one alert, not five. A repeat is a message that says
    # nothing the student hasn't already been alerted to; a rep confirming a rumour is new.
    told = [row for row in earlier if row["alerted"]
            and (not official or row["channel"] in officials or people.is_rep(row["sender"]))]
    alert_now = soon and fresh and not _nothing_new(f"{checked.quote}\n{message.text}", told, lesson)
    if alert_now:
        store.add_detail(course=course, message_id=message.id, quote=checked.quote, summary="class_alerted")
    return ClassUpdate(course, message, checked.quote, official, lesson, starts, earlier, alert_now=alert_now)


def news_since(store: Store, course: str, since: datetime, lesson: dict | None, *,
               before: datetime | None = None) -> list:
    """Class updates kept since `since` that still differ from the timetable. Leaves out any row
    that only restates it (kept before the timetable was compared), so it's never shown or counted."""
    return [row for row in store.class_updates_for(course, since, before=before)
            if differs_from_timetable(f"{row['quote']}\n{row['text']}", lesson)]


_MOVED = re.compile(r"\b(mov(?:ed|ing|e)|chang(?:ed|e|ing)|shift(?:ed)?|relocat\w*|instead|new (?:venue|time)|"
                    r"postpon\w*|resched\w*|brought forward)\b", re.IGNORECASE)
_OFF = re.compile(r"\b(not (?:hold|holding|come|coming)|won'?t (?:hold|come)|cancel+(?:ed|led)?|suspend\w*|absent|"
                  r"not around|isn'?t coming)\b", re.IGNORECASE)
_ONLINE = re.compile(r"\b(online|virtual|zoom|google meet)\b", re.IGNORECASE)


def claims(text: str, lesson: dict | None) -> set[str]:
    """What a class update says, as tokens: 'moved', 'off', 'online', each venue other than the
    timetable's ('hallc'), and each start time other than the timetable's ('12:00')."""
    said = set()
    if _MOVED.search(text):
        said.add("moved")
    if _OFF.search(text) or _NO_CLASS.search(text):
        said.add("off")
    if _ONLINE.search(text):
        said.add("online")
    venue = _norm(lesson.get("venue", "")) if lesson else ""
    for match in _VENUE.finditer(text):
        name = _norm(match.group(0))
        if name and not (venue and (name in venue or venue in name)):
            said.add(name)
    start = tuple(int(x) for x in lesson["start"].split(":")) if lesson else None
    for match in _TIME.finditer(text):
        if match.group(1):
            hour, minute = int(match.group(1)) % 12 + (12 if match.group(3).lower() == "pm" else 0), int(match.group(2) or 0)
        else:
            hour, minute = int(match.group(4)), int(match.group(5))
        if (hour, minute) != start:
            said.add(f"{hour:02d}:{minute:02d}")
    return said


_BARE_VENUES = {"hall", "lab", "lt", "room", "theatre", "theater", "auditorium", "hslt", "classroom"}


def what_changed(text: str, lesson: dict | None) -> tuple[str, str | None]:
    """For the headline: ('venue', 'Hall E'), ('time', '12:00'), ('off', None), ('online', None) or
    ('changed', None). A new venue or time wins: "No o, the class is in Hall E" is a move, not a cancellation."""
    venue = _norm(lesson.get("venue", "")) if lesson else ""
    for match in _VENUE.finditer(text):
        name = _norm(match.group(0))
        if name and name not in _BARE_VENUES and not (venue and (name in venue or venue in name)):
            said = " ".join(match.group(0).split())
            return "venue", said[:1].upper() + said[1:]
    start = tuple(int(x) for x in lesson["start"].split(":")) if lesson else None
    for match in _TIME.finditer(text):
        if match.group(1):
            hour, minute = int(match.group(1)) % 12 + (12 if match.group(3).lower() == "pm" else 0), int(match.group(2) or 0)
        else:
            hour, minute = int(match.group(4)), int(match.group(5))
        if (hour, minute) != start:
            return "time", f"{hour:02d}:{minute:02d}"
    if _OFF.search(text) or _NO_CLASS.search(text):
        return "off", None
    if _ONLINE.search(text):
        return "online", None
    return "changed", None


def _nothing_new(text: str, told: list, lesson: dict | None) -> bool:
    """True if everything this message says was in an update the student was already alerted to."""
    if not told:
        return False
    said = claims(text, lesson)
    if not said:  # nothing to compare: only the very same words count as a repeat
        return any(_norm(text) == _norm(f"{row['quote']}\n{row['text']}") for row in told)
    already = set().union(*(claims(f"{row['quote']}\n{row['text']}", lesson) for row in told))
    return said <= already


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
