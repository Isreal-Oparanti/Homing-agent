"""The deadline book and the calendar, end to end on stored messages and checked labels."""

from datetime import datetime
from zoneinfo import ZoneInfo

from homing.agent.deadlines import DeadlineBook, item_for
from homing.agent.judge import explain
from homing.audit.trace import Trace, read_trace
from homing.clock import FastClock
from homing.records import Message, Sorting
from homing.store.repo import Store
from homing.tools.calendar import Calendar
from homing.verify.labels import check_sorting

LAGOS = ZoneInfo("Africa/Lagos")
MON = datetime(2026, 11, 23, 14, 2, tzinfo=LAGOS)
TUE = datetime(2026, 11, 24, 16, 10, tzinfo=LAGOS)


def test_item_for():
    assert item_for("CSC 505 assignment 2 is due Thursday") == "assignment 2"
    assert item_for("CPE 405 Test that we have on Tuesday") == "test"
    assert item_for("submit our SIWES report on Friday") == "siwes report"
    assert item_for("see you in class") == "deadline"


def setup(tmp_path):
    store = Store.open(tmp_path / ".homing" / "homing.db")
    store.set_profile("reps", ["Ada Rep"], sure=True)
    clock = FastClock(datetime(2026, 11, 23, 9, 0, tzinfo=LAGOS))
    trace = Trace(tmp_path / "t.jsonl", "r_test", clock)
    calendar = Calendar(tmp_path / ".homing" / "calendar.ics", tmp_path / ".homing", store)
    return store, DeadlineBook(store, trace, clock, calendar, LAGOS), trace, calendar


def post(store, book, mid, sender, when, text, quote, due_text, basis, direction="neutral", kind="deadline"):
    message = Message(mid, "test", "CSC 500L", sender, when, text)
    store.add_message(message, seen_at=when)
    sorting = Sorting(mid, kind, "CSC 505", quote, due_text, basis, direction, "m")
    checked = check_sorting(sorting, message, tz=LAGOS)
    assert checked.verified
    store.save_sorting(  # as the pipeline does, so rebuild() can replay it
        message_id=mid,
        kind=kind,
        course=checked.course,
        quote=checked.quote,
        fields={
            "due_text": due_text,
            "due_at": checked.due_at.isoformat() if checked.due_at else None,
            "due_has_time": checked.due_has_time,
            "basis": basis,
            "direction": direction,
        },
        model="m",
        verified=True,
        dropped_reason="",
    )
    return book.consider(message, sorting, checked)


def test_the_csc505_story_end_to_end(tmp_path):
    store, book, trace, calendar = setup(tmp_path)
    post(store, book, "m1", "Ada Rep", MON, "CSC 505 assignment 2 is due Thursday. Submit at the start of class.",
         "CSC 505 assignment 2 is due Thursday", "Thursday", "passed_on")
    change = post(store, book, "m2", "Kemi", TUE,
                  "Dr Ade said in class today that the CSC 505 assignment 2 is now Friday, not Thursday.",
                  "the CSC 505 assignment 2 is now Friday", "Friday", "first_hand", "less_work", "change")
    post(store, book, "m3", "Tolu", TUE.replace(minute=40), "I was there too, he said Friday for assignment 2.",
         "he said Friday for assignment 2", "Friday", "first_hand", "less_work", "change")

    assert change.decision.status == "disputed"
    deadline = store.find_deadline("CSC 505", "assignment 2")
    assert deadline["status"] == "disputed"
    assert deadline["planning_due_at"] == "2026-11-26T22:59:00Z"  # Thursday 23:59 Lagos

    text = explain(deadline, store.claims_for(deadline["id"]), LAGOS)
    assert text.startswith("CSC 505 assignment 2: Thu 26 Nov or Fri 27 Nov, not settled yet.")
    assert "Plan for Thu 26 Nov" in text

    ics = calendar.path.read_text(encoding="utf-8")
    assert "SUMMARY:CSC 505 assignment 2 (date disputed)" in ics and "STATUS:TENTATIVE" in ics

    trace.close()
    decisions = [e for e in read_trace(tmp_path / "t.jsonl") if e["type"] == "decision"]
    assert decisions[-1]["detail"]["status"] == "disputed"

    # Rebuilding from the stored labels gives the same answer, and the reply joins the same deadline.
    DeadlineBook(store, None, book.clock, calendar, LAGOS).rebuild()
    rebuilt = store.find_deadline("CSC 505", "assignment 2")
    assert rebuilt["status"] == "disputed"
    assert len(store.claims_for(rebuilt["id"])) == 3
    assert store.find_deadline("General", "assignment 2") is None


def test_the_same_work_weeks_later_is_a_new_deadline(tmp_path):
    store, book, _, _ = setup(tmp_path)
    oct_mon = datetime(2026, 10, 26, 9, 0, tzinfo=LAGOS)
    post(store, book, "a1", "Ada Rep", oct_mon, "Submit your CSC 505 logbook tomorrow by 9:30am",
         "Submit your CSC 505 logbook tomorrow by 9:30am", "tomorrow by 9:30am", "passed_on")
    post(store, book, "a2", "Ada Rep", oct_mon.replace(day=27, hour=7), "CSC 505 logbook: before 9:30am today",
         "CSC 505 logbook: before 9:30am today", "today", "passed_on")
    post(store, book, "a3", "Ada Rep", datetime(2026, 11, 10, 9, 0, tzinfo=LAGOS),
         "Come and collect your CSC 505 logbook Friday", "collect your CSC 505 logbook Friday", "Friday", "passed_on")
    logbooks = store.deadlines_for("CSC 505", "logbook")
    assert len(logbooks) == 2  # October's submission and November's collection
    assert sorted(len(store.claims_for(d["id"])) for d in logbooks) == [1, 2]


def test_a_reply_with_no_course_or_work_joins_the_deadline_being_discussed(tmp_path):
    store, book, _, _ = setup(tmp_path)
    post(store, book, "e1", "Ada Rep", MON, "CSC 505 essay is due Friday", "CSC 505 essay is due Friday", "Friday", "passed_on")
    message = Message("e2", "test", "CSC 500L", "Tolu", MON.replace(minute=30), "the portal actually closes Monday")
    store.add_message(message, seen_at=message.sent_at)
    sorting = Sorting("e2", "change", "", "the portal actually closes Monday", "Monday", "first_hand", "less_work", "m")
    book.consider(message, sorting, check_sorting(sorting, message, tz=LAGOS))
    essay = store.find_deadline("CSC 505", "essay")
    assert len(store.claims_for(essay["id"])) == 2


def test_the_same_message_is_one_claim(tmp_path):
    store, book, _, _ = setup(tmp_path)
    post(store, book, "m1", "Ada Rep", MON, "CSC 505 test holds Thursday", "CSC 505 test holds Thursday", "Thursday", "passed_on")
    message = store.message("m1")
    sorting = Sorting("m1", "deadline", "CSC 505", "CSC 505 test holds Thursday", "Thursday", "passed_on", "neutral", "m")
    assert book.consider(message, sorting, check_sorting(sorting, message, tz=LAGOS)) is None
    assert len(store.claims_for(store.find_deadline("CSC 505", "test")["id"])) == 1
