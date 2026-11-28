"""S8: what goes in each brief, when each brief is due, and sending them on a fast clock."""

import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from homing.agent.briefs import before_class, friday, morning, run_briefs, upcoming
from homing.clock import FastClock
from homing.store.repo import Store
from homing.tools.notify import ConsoleNotifier

LAGOS = ZoneInfo("Africa/Lagos")
TIMETABLE = [
    {"day": "Monday", "start": "10:00", "end": "12:00", "course": "CSC 505", "venue": "HSLT B"},
    {"day": "Thursday", "start": "08:00", "end": "10:00", "course": "CPE 517", "venue": "Step B"},
]
SUNDAY_NIGHT = datetime(2026, 11, 29, 22, 0, tzinfo=LAGOS)
MONDAY_MORNING = datetime(2026, 11, 30, 7, 0, tzinfo=LAGOS)


def seeded(tmp_path):
    store = Store.open(tmp_path / "homing.db")
    store.set_profile("timetable", TIMETABLE, sure=True)
    deadline = store.create_deadline("CSC 505", "assignment 1", SUNDAY_NIGHT)
    store.update_deadline(
        deadline,
        status="disputed",
        planning_due_at=datetime(2026, 12, 1, 10, 0, tzinfo=LAGOS),
        settled_due_at=None,
        updated_at=SUNDAY_NIGHT,
    )
    store.add_material(course="CSC 505", sha256="abc", display_name="CSC505 Week 6.pdf", path="x",
                       first_message_id=None, replaces_id=None, added_at=SUNDAY_NIGHT)
    return store


def test_upcoming_slots_follow_the_timetable():
    slots = upcoming(SUNDAY_NIGHT, TIMETABLE, LAGOS, days=5)
    kinds = [(s.kind, s.when.strftime("%a %H:%M")) for s in slots]
    assert kinds[:2] == [("morning", "Mon 07:00"), ("before_class", "Mon 09:00")]
    assert ("before_class", "Thu 07:00") in kinds and ("friday", "Fri 18:00") not in kinds  # 5 days from Sun: Sun..Thu
    assert ("friday", "Fri 18:00") in [(s.kind, s.when.strftime("%a %H:%M")) for s in upcoming(SUNDAY_NIGHT, TIMETABLE, LAGOS, days=7)]


def test_morning_brief(tmp_path):
    text = morning(seeded(tmp_path), MONDAY_MORNING, LAGOS)
    assert text.startswith("☀️ <b>Morning! Here's your Monday, 30 Nov</b>")
    assert "• <b>10am</b> CSC 505 · HSLT B" in text
    assert "• <b>Tue 1 Dec, 10am (tomorrow)</b> · CSC 505 Assignment 1 ⚠️ <i>not settled: plan for this</i>" in text
    assert "• <b>CSC505 Week 6.pdf</b> (CSC 505)" in text


def test_before_class_brief(tmp_path):
    text = before_class(seeded(tmp_path), TIMETABLE[0], MONDAY_MORNING.replace(hour=9), LAGOS)
    assert text.startswith("⏰ <b>CSC 505 in an hour</b>\n10am–12pm · HSLT B")
    assert "Assignment 1" in text and "📎 <b>Latest notes</b>\n• <b>CSC505 Week 6.pdf</b> (CSC 505)" in text


def test_friday_brief(tmp_path):
    text = friday(seeded(tmp_path), datetime(2026, 11, 27, 18, 0, tzinfo=LAGOS), LAGOS)
    assert text.startswith("🗓️ <b>Your week ahead</b> (30 Nov – 4 Dec)")
    assert "<b>Mon</b>  CSC 505 10am · HSLT B" in text and "<b>Thu</b>  CPE 517 8am · Step B" in text
    assert text.endswith("Have a good weekend 👋")


def test_nothing_due_and_no_classes_read_kindly(tmp_path):
    store = Store.open(tmp_path / "homing.db")
    text = morning(store, MONDAY_MORNING, LAGOS)
    assert "No classes today. Enjoy the breather" in text and "Nothing due this week that I know of" in text


def test_briefs_go_out_in_order_on_a_fast_clock(tmp_path):
    """Deterministic: speed 0 jumps straight to each brief, and the test stops after two."""
    store = seeded(tmp_path)
    clock = FastClock(SUNDAY_NIGHT, speed=0)
    shown = []

    async def go():
        two = asyncio.Event()

        def out(text):
            shown.append(text)
            if len(shown) == 2:
                two.set()

        notifier = ConsoleNotifier(store, None, clock, LAGOS, out=out)
        task = asyncio.create_task(run_briefs(store, clock, LAGOS, notifier, None, persist=False))
        await asyncio.wait_for(two.wait(), timeout=5)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    asyncio.run(go())
    assert len(shown) == 2
    assert "(morning)" in shown[0] and "Mon 30 Nov 07:0" in shown[0]
    assert "(before_class)" in shown[1] and "CSC 505 in an hour" in shown[1]
    assert "<b>" not in shown[1]  # the terminal gets plain text


def test_a_brief_missed_by_a_jump_is_skipped_not_sent_late(tmp_path):
    store = seeded(tmp_path)
    clock = FastClock(SUNDAY_NIGHT, speed=0)
    shown = []
    notifier = ConsoleNotifier(store, None, clock, LAGOS, out=shown.append)

    async def go():
        clock.jump_to(MONDAY_MORNING + timedelta(hours=3))  # 10:00: both Monday briefs are over an hour late
        task = asyncio.create_task(run_briefs(store, clock, LAGOS, notifier, None))
        await asyncio.sleep(0.05)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    asyncio.run(go())
    assert not any("Mon 30 Nov 07" in s or "Mon 30 Nov 09" in s for s in shown)
