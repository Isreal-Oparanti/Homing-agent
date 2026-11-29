"""Who stands behind a date: a classmate's date says it isn't confirmed, and the rep saying the
same date later sends one "Confirmed" message (Isreal's live test, 29 Nov: a TPD 501 test date
from a classmate, with no source, came as a plain "New … On your calendar ✅")."""

import json
from datetime import timedelta

from homing.agent.alerts import why_alert
from homing.agent.case_desk import CaseDesk, goal_for
from homing.agent.deadlines import Change
from homing.agent.messages import FROM_GROUP, FROM_REP, UNCONFIRMED, WITH_DOCUMENT, alert, backing
from tests.test_cases import NOW, Fixed, world
from tests.test_deadlines import LAGOS, MON, TUE, post, setup

SAID = "CSC 505 test is Thursday by 10am"


def message_for(store, change, now, reason):
    return alert(reason, store.deadline(change.deadline_id), store.claims_for(change.deadline_id), LAGOS, now,
                 before_planning=change.before_planning, reps=["Ada Rep"])


def test_a_classmates_date_says_it_isnt_confirmed_and_the_rep_confirming_it_is_one_message(tmp_path):
    store, book, _, _ = setup(tmp_path)
    new = post(store, book, "m1", "Kemi", MON, SAID, SAID, "Thursday by 10am", "unknown")
    assert why_alert(new, MON) == "new, and due soon"
    text = message_for(store, new, MON, "new, and due soon")
    assert text == (
        "📌 <b>CSC 505 Test is due Thu 26 Nov, 10am</b>\n\n"
        "Kemi posted this in CSC 500L today at 2:02pm:\n"
        "<blockquote>CSC 505 test is Thursday by 10am</blockquote>\n\n"
        + UNCONFIRMED
    )

    rep = post(store, book, "m2", "Ada Rep", TUE, f"Yes o, {SAID}", SAID, "Thursday by 10am", "passed_on")
    assert rep.confirmed and why_alert(rep, TUE) == "confirmed"
    text = message_for(store, rep, TUE, "confirmed")
    assert text == (
        "✅ <b>Confirmed: CSC 505 Test is due Thu 26 Nov, 10am</b>\n\n"
        "Ada Rep (rep) posted the same date in CSC 500L today at 4:10pm:\n"
        "<blockquote>CSC 505 test is Thursday by 10am</blockquote>\n\n"
        "Nothing changes, you already had this date."
    )

    later = TUE + timedelta(minutes=30)
    assert post(store, book, "m3", "Ada Rep", later, f"Reminder: {SAID}", SAID, "Thursday by 10am", "passed_on") is None
    assert post(store, book, "m4", "Tolu", later, SAID, SAID, "Thursday by 10am", "unknown") is None  # an echo


def test_the_rep_first_is_confirmed_in_the_new_alert_itself(tmp_path):
    store, book, _, _ = setup(tmp_path)
    new = post(store, book, "m1", "Ada Rep", MON, SAID, SAID, "Thursday by 10am", "passed_on")
    assert not new.confirmed  # it's new: the "New" alert already says it's from the rep
    assert message_for(store, new, MON, "new, and due soon").endswith(FROM_REP)


def test_backing_says_rep_group_document_or_neither():
    plain = {"sender": "Kemi", "channel": "Class Chat", "attachments": "[]"}
    outline = {**plain, "attachments": json.dumps([{"kind": "document"}])}
    rep = {**plain, "sender": "Ada Rep"}
    official = {**plain, "channel": "CSC 505 Announcements"}
    assert backing([plain]) == UNCONFIRMED
    assert backing([plain, outline]) == WITH_DOCUMENT
    assert backing([plain, rep], reps=["Ada Rep"]) == FROM_REP
    assert backing([official], officials=["CSC 505 Announcements"]) == FROM_GROUP


def test_a_confirmation_does_not_run_the_case_again(tmp_path):
    store, trace, _, deadline, _, _ = world(tmp_path)
    case_id = store.open_case(deadline["id"], goal_for(deadline), NOW)
    store.update_case(case_id, NOW, status="ready")
    desk = CaseDesk(store, None, Fixed(), trace)
    decision = type("D", (), {"status": "settled"})()
    desk.notice(Change(deadline["id"], deadline["course"], deadline["item"], "settled", decision, confirmed=True))
    assert store.case(case_id)["status"] == "ready" and desk.queue.empty()  # same date, same kit, no tokens
