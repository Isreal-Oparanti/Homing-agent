"""Review pass 2 (29 Nov): what could crash, lose work, or quietly be wrong in layers 1–5 and class updates."""

import asyncio
from datetime import datetime, timedelta

from homing.agent.briefs import before_class, morning
from homing.agent.case_tools import CaseTools
from homing.agent.case_desk import CaseDesk, goal_for
from homing.agent.kit import kit_markdown
from homing.agent.live import note_taker
from homing.audit.trace import Trace, read_trace
from homing.clock import RealClock
from homing.privacy import Masker
from tests.test_cases import LAGOS, NOW, Fixed, act, planner, runner_for, world
from tests.test_class_updates import SUNDAY_NIGHT, TIMETABLE, post, setup_store


def test_a_file_that_breaks_the_notes_step_never_stops_the_live_agent(tmp_path):
    done = []

    class Library:
        async def take_notes(self, material_id, gateway, model):
            if material_id == 1:
                raise RuntimeError("a broken file")
            done.append(material_id)

    trace = Trace(tmp_path / "t.jsonl", "r_test", RealClock())

    async def go():
        queue = asyncio.Queue()
        for material_id in (1, 2):
            queue.put_nowait(material_id)
        task = asyncio.create_task(note_taker(queue, Library(), None, "m", trace))
        while not done:
            await asyncio.sleep(0.01)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    asyncio.run(go())
    assert done == [2]
    errors = [e for e in read_trace(trace.path) if e["type"] == "tool_error"]
    assert errors and "a broken file" in errors[0]["summary"]


def test_cases_cut_off_or_never_run_are_picked_up_at_start(tmp_path):
    store, trace, book, deadline, _, _ = world(tmp_path)
    case_id = store.open_case(deadline["id"], goal_for(deadline), NOW)
    store.update_case(case_id, NOW, status="working")  # Homing stopped mid-run
    desk = CaseDesk(store, None, Fixed(), trace)
    assert desk.sweep() == [case_id]
    assert store.case(case_id)["status"] == "stale" and "cut off" in store.case(case_id)["reason"]
    assert desk.sweep() == []  # already queued: not listed twice


def test_a_tool_that_fails_on_odd_arguments_costs_a_step_not_the_case(tmp_path):
    store, trace, book, deadline, _, _ = world(tmp_path)
    tools = CaseTools(store, Masker(), LAGOS, deadline=deadline, notebook=[], book=book, now=NOW)
    outcome = tools.run({"tool": "read_pages", "material_id": "not a number", "pages": [1]})
    assert not outcome.ok and "couldn't run on those arguments (ValueError)" in outcome.seen


def test_a_run_that_changes_nothing_does_not_message_the_student_again(tmp_path):
    store, trace, book, deadline, _, slides = world(tmp_path)
    case_id = store.open_case(deadline["id"], goal_for(deadline), NOW)
    script = [act("note", note_kind="scope", message_id="m1", quote="chapters 1 to 4"), act("finish")]
    handler, _ = planner(script * 2)
    shown = []
    runner, gateway = runner_for(tmp_path, store, trace, book, handler, out=shown.append)
    asyncio.run(runner.run(case_id))
    first = len(shown)
    store.update_case(case_id, NOW, status="stale", reason="the deadline changed")
    asyncio.run(runner.run(case_id))  # the same notebook, so the same kit
    asyncio.run(gateway.aclose())
    assert first == 2 and len(shown) == 2  # the kit message and its file, once
    ready = [e for e in read_trace(trace.path) if e["type"] == "case_ready"]
    assert ready[-1]["detail"]["unchanged"] is True


def test_a_cancelled_test_closes_its_case_and_an_undated_kit_says_so(tmp_path):
    store, trace, book, deadline, _, _ = world(tmp_path)
    case_id = store.open_case(deadline["id"], goal_for(deadline), NOW)
    store.update_case(case_id, NOW, status="ready")
    store.update_deadline(deadline["id"], status="cancelled", planning_due_at=None, settled_due_at=None, updated_at=NOW)
    desk = CaseDesk(store, None, Fixed(), trace)
    change = type("Change", (), {"deadline_id": deadline["id"], "decision": type("D", (), {"status": "cancelled"})()})()
    desk.notice(change)
    assert store.case(case_id)["status"] == "closed" and desk.queue.empty()  # no re-run, no tokens
    undated = {"course": "CSC 505", "item": "test", "status": "undated", "planning_due_at": None}
    assert "**When:** no date yet." in kit_markdown(1, undated, [], 1, LAGOS, NOW)


def test_one_rumour_repeated_is_one_alert_but_a_rep_always_alerts(tmp_path):
    store = setup_store(tmp_path)
    first = post(store, 1, "Tolu", "CPE 517 class tomorrow has moved to Lab 4", SUNDAY_NIGHT, SUNDAY_NIGHT)
    later = SUNDAY_NIGHT + timedelta(minutes=5)
    again = post(store, 2, "Femi", "CPE 517 tomorrow is in Lab 4 o", later, later)
    rep = post(store, 3, "Ada Okafor", "Yes, CPE 517 tomorrow is in Lab 4", later, later)
    assert first.alert_now and not again.alert_now and rep.alert_now


def test_briefs_show_this_weeks_updates_only_and_the_morning_flags_a_moved_class(tmp_path):
    store = setup_store(tmp_path)
    last_week = datetime(2026, 11, 23, 6, 0, tzinfo=LAGOS)  # before last Monday's CPE 517
    post(store, 1, "Ada Okafor", "No CPE 517 class today", last_week, last_week)
    post(store, 2, "Ada Okafor", "CPE 517 tomorrow is in Lab 4", SUNDAY_NIGHT, SUNDAY_NIGHT)
    monday_7am = datetime(2026, 11, 30, 7, 0, tzinfo=LAGOS)
    brief = before_class(store, TIMETABLE[0], monday_7am, LAGOS)
    assert "CPE 517 tomorrow is in Lab 4" in brief and "No CPE 517 class today" not in brief
    text = morning(store, monday_7am, LAGOS)
    assert "<b>8am</b> CPE 517 · Lab 2\n   📣 “CPE 517 tomorrow is in Lab 4” — Ada Okafor (rep)" in text
