"""Briefs: the morning, before each class, and Friday's week ahead. See docs/01-architecture.md#3-briefs-on-the-clock.

Built by code from the database, so every date, course and file in a brief is one
Homing actually holds. The scheduler sends each one at its time on the agent's clock,
so a replay at 3,600x sends them in order too.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta, tzinfo

from homing.agent.setup import WEEKDAYS
from homing.audit.trace import Trace
from homing.clock import Clock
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


def _local(iso_text: str, tz: tzinfo) -> datetime:
    return datetime.fromisoformat(iso_text.replace("Z", "+00:00")).astimezone(tz)


def _due_line(deadline, tz: tzinfo) -> str:
    when = _local(deadline["planning_due_at"], tz)
    stamp = f"{when:%a %d %b}" + ("" if (when.hour, when.minute) == (23, 59) else f" {when:%H:%M}")
    note = {
        "disputed": " (not settled yet: plan for this date)",
        "cancelled": " (cancelled)",
    }.get(deadline["status"], "")
    return f"- {deadline['course']} {deadline['item']}: {stamp}{note}"


def _classes_on(timetable: list[dict], day: datetime) -> list[dict]:
    name = WEEKDAYS[day.weekday()]
    return sorted((c for c in timetable if c["day"] == name), key=lambda c: c["start"])


def morning(store: Store, now: datetime, tz: tzinfo) -> str:
    local = now.astimezone(tz)
    timetable = store.get_profile("timetable", [])
    lines = [f"Good morning. {local:%A %d %B}."]
    today = _classes_on(timetable, local)
    if today:
        lines.append("Classes today:")
        lines += [f"- {c['course']} {c['start']}-{c['end']} at {c['venue']}" for c in today]
    else:
        lines.append("No classes on your timetable today.")
    due = store.deadlines_due_between(now, now + timedelta(days=7))
    lines.append("Due in the next 7 days:" if due else "Nothing due in the next 7 days that I know of.")
    lines += [_due_line(d, tz) for d in due]
    new = store.materials_added_since(now - timedelta(days=1))
    if new:
        lines.append("New in your library:")
        lines += [f"- {m['display_name']} ({m['course']})" for m in new[:8]]
    return "\n".join(lines)


def before_class(store: Store, lesson: dict, now: datetime, tz: tzinfo) -> str:
    course = lesson["course"]
    lines = [f"{course} in about an hour: {lesson['start']}-{lesson['end']} at {lesson['venue']}."]
    due = [d for d in store.deadlines_due_between(now, now + timedelta(days=14)) if d["course"] == course]
    if due:
        lines.append(f"Due for {course}:")
        lines += [_due_line(d, tz) for d in due]
    else:
        lines.append(f"Nothing due for {course} that I know of.")
    notes = store.latest_materials(course)
    if notes:
        lines.append(f"Latest {course} notes in your library:")
        lines += [f"- {m['display_name']}" for m in notes]
    return "\n".join(lines)


def friday(store: Store, now: datetime, tz: tzinfo) -> str:
    local = now.astimezone(tz)
    monday = (local + timedelta(days=(7 - local.weekday()) % 7 or 7)).replace(hour=0, minute=0, second=0, microsecond=0)
    timetable = store.get_profile("timetable", [])
    lines = [f"Your week ahead ({monday:%a %d %b} to {monday + timedelta(days=4):%a %d %b}):"]
    for offset in range(5):
        day = monday + timedelta(days=offset)
        classes = _classes_on(timetable, day)
        if classes:
            lines.append(f"{day:%a}: " + "; ".join(f"{c['course']} {c['start']} at {c['venue']}" for c in classes))
    due = store.deadlines_due_between(now, monday + timedelta(days=7))
    lines.append("Due before next weekend:" if due else "Nothing due before next weekend that I know of.")
    lines += [_due_line(d, tz) for d in due]
    return "\n".join(lines)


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
