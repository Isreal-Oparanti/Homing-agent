"""Briefs: the morning, before each class, and Friday's week ahead. See docs/01-architecture.md#3-briefs-on-the-clock.

Built by code from the database, so every date, course and file in a brief is one
Homing actually holds. The scheduler sends each one at its time on the agent's clock,
so a replay at 3,600x sends them in order too.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, time, timedelta, tzinfo

from homing.agent import messages
from homing.agent.class_updates import news_since, since_last_class
from homing.agent.setup import WEEKDAYS
from homing.audit.trace import Trace
from homing.clock import Clock
from homing.reading.compare import Changes, describe
from homing.reading.notes import one_line
from homing.store.repo import Store

MORNING = time(7, 0)
FRIDAY_EVENING = time(18, 0)
BEFORE_CLASS = timedelta(minutes=60)
SKIP_IF_LATER_THAN = timedelta(hours=1)  # a brief missed by more than this is skipped, not sent late


@dataclass(frozen=True)
class Slot:
    when: datetime
    kind: str  # morning, before_class, friday
    key: str
    lesson: dict | None = None


def _classes_on(timetable: list[dict], day: datetime) -> list[dict]:
    name = WEEKDAYS[day.weekday()]
    return sorted((c for c in timetable if c["day"] == name), key=lambda c: c["start"])


def library_items(store: Store, rows: list) -> list[dict]:
    """Files as the briefs show them: what each covers (from its checked notes) and what changed."""
    items = []
    for row in rows:
        about = ""
        if row["read_status"] == "read":
            about = one_line(store.notes_for(row["id"]), row["page_unit"], row["page_count"] or 0)
        changed = ""
        if row["replaces_id"] is not None and row["changes"]:
            changed = describe(Changes.from_dict(json.loads(row["changes"])), row["page_unit"] or "page")
        items.append({"display_name": row["display_name"], "course": row["course"], "about": about, "changed": changed})
    return items


def _current(store: Store, rows: list) -> list:
    """Leave out files a newer version has already replaced."""
    replaced = {row["replaces_id"] for row in store.all_materials() if row["replaces_id"] is not None}
    return [row for row in rows if row["id"] not in replaced]


def morning(store: Store, now: datetime, tz: tzinfo) -> str:
    """Today's classes, what's due this week, new files since yesterday. Gathered here, worded in messages.py."""
    local = now.astimezone(tz)
    timetable = store.get_profile("timetable", [])
    classes = _classes_on(timetable, local)
    # A class whose venue or time changed shouldn't be listed as the timetable says without the update.
    updates = {}
    for lesson in classes:
        rows = news_since(store, lesson["course"], since_last_class(timetable, lesson["course"], now, tz), lesson)
        if rows:
            updates[lesson["course"]] = messages.update_lines(rows[-2:], store.get_profile("reps", []),
                                                              store.get_profile("trusted", []))
    text = messages.morning(
        local,
        classes,
        store.deadlines_due_between(now, now + timedelta(days=7)),
        library_items(store, _current(store, store.materials_added_since(now - timedelta(days=1)))),
        tz,
        now,
        updates,
    )
    # A class update that named no course is never an alert (a guess could send the student to the wrong
    # room), so the brief is where it's seen, as said, with who said it.
    unplaced = store.class_updates_for("", now - timedelta(days=1))
    if unplaced:
        reps, trusted = store.get_profile("reps", []), store.get_profile("trusted", [])
        text += "\n\n📣 <b>Said without naming a course</b>\n" + "\n".join(
            f"• {messages.esc(messages.who(row, reps, trusted))} said “{messages.esc(messages.short(row['quote'], 100))}”"
            f" in {messages.esc(row['channel'])}, but didn't say which course." for row in unplaced[-3:])
    return text


def before_class(store: Store, lesson: dict, now: datetime, tz: tzinfo) -> str:
    course = lesson["course"]
    due = [d for d in store.deadlines_due_between(now, now + timedelta(days=14)) if d["course"] == course]
    since = since_last_class(store.get_profile("timetable", []), course, now, tz)  # not last week's class
    updates = messages.update_lines(news_since(store, course, since, lesson),
                                    store.get_profile("reps", []), store.get_profile("trusted", []))
    return messages.before_class(lesson, due, library_items(store, store.latest_materials(course)), tz, now, updates)


def friday(store: Store, now: datetime, tz: tzinfo) -> str:
    local = now.astimezone(tz)
    monday = (local + timedelta(days=(7 - local.weekday()) % 7 or 7)).replace(hour=0, minute=0, second=0, microsecond=0)
    timetable = store.get_profile("timetable", [])
    week = [(monday + timedelta(days=i), _classes_on(timetable, monday + timedelta(days=i))) for i in range(5)]
    due = store.deadlines_due_between(now, monday + timedelta(days=7))
    new_files = library_items(store, _current(store, store.materials_added_since(now - timedelta(days=7))))
    return messages.friday(monday, week, due, tz, now, new_files)


def upcoming(now: datetime, timetable: list[dict], tz: tzinfo, days: int = 8) -> list[Slot]:
    """Every brief from now for the next few days, in time order."""
    slots: list[Slot] = []
    local_now = now.astimezone(tz)
    for offset in range(days):
        day = (local_now + timedelta(days=offset)).date()
        stamp = day.isoformat()
        slots.append(Slot(datetime.combine(day, MORNING, tzinfo=tz), "morning", f"morning:{stamp}"))
        if day.weekday() == 4:
            slots.append(Slot(datetime.combine(day, FRIDAY_EVENING, tzinfo=tz), "friday", f"friday:{stamp}"))
        for lesson in timetable:
            if lesson["day"] == WEEKDAYS[day.weekday()]:
                hour, minute = (int(x) for x in lesson["start"].split(":"))
                start = datetime.combine(day, time(hour, minute), tzinfo=tz)
                slots.append(
                    Slot(start - BEFORE_CLASS, "before_class", f"class:{stamp}:{lesson['course']}:{lesson['start']}", lesson)
                )
    return sorted((s for s in slots if s.when >= now - SKIP_IF_LATER_THAN), key=lambda s: s.when)


def compose(slot: Slot, store: Store, now: datetime, tz: tzinfo) -> str:
    if slot.kind == "morning":
        return morning(store, now, tz)
    if slot.kind == "friday":
        return friday(store, now, tz)
    return before_class(store, slot.lesson or {}, now, tz)


async def run_briefs(
    store: Store, clock: Clock, tz: tzinfo, notifier, trace: Trace | None, *, persist: bool = True
) -> None:
    """Send each brief at its time on the agent's clock. Runs until cancelled.

    persist=False (replays) keeps the record of sent briefs in memory only, so a replay's
    simulated week can never mark the student's real briefs as already sent.
    """
    sent: set[str] = set(store.get_profile("briefs_sent", [])) if persist else set()
    while True:
        now = clock.now()
        slots = [s for s in upcoming(now, store.get_profile("timetable", []), tz) if s.key not in sent]
        if not slots:
            await clock.sleep_until(now + timedelta(hours=6))
            continue
        slot = slots[0]
        await clock.sleep_until(slot.when)
        late = clock.now() - slot.when
        sent.add(slot.key)
        if persist:
            store.set_profile("briefs_sent", sorted(sent)[-200:], sure=True)
        if late > SKIP_IF_LATER_THAN:
            if trace is not None:
                trace.emit("brief_skipped", f"{slot.kind} brief missed by {late}", key=slot.key)
            continue
        await notifier.send(compose(slot, store, clock.now(), tz), kind=slot.kind)
