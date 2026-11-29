"""What the student reads: the alert wording for each kind of change, escaping, and plain text."""

from datetime import datetime
from zoneinfo import ZoneInfo

from homing.agent.messages import alert, clock, quote, title, to_plain, when

LAGOS = ZoneInfo("Africa/Lagos")
NOW = datetime(2026, 11, 28, 11, 30, tzinfo=LAGOS)  # Saturday


def deadline(status="settled", planning="2026-11-29T09:00:00Z", course="CSC 505", item="assignment 1"):
    return {"course": course, "item": item, "status": status, "planning_due_at": planning}


def claim(sender, due_at, quote_text, basis="passed_on", weight=1, minute=0, channel="Class of Weirdos"):
    return {"sender": sender, "due_at": due_at, "quote": quote_text, "basis": basis, "weight": weight,
            "sent_at": f"2026-11-28T10:{minute:02d}:00Z", "channel": channel}


TOMORROW = "2026-11-29T09:00:00Z"  # Sun 29 Nov, 10am Lagos
FRIDAY = "2026-12-04T22:59:00Z"  # Fri 4 Dec, no time given


def test_small_pieces():
    assert clock(datetime(2026, 1, 1, 10, 0)) == "10am" and clock(datetime(2026, 1, 1, 17, 30)) == "5:30pm"
    assert clock(datetime(2026, 1, 1, 12, 0)) == "12 noon"
    assert when(datetime(2026, 11, 29, 10, 0, tzinfo=LAGOS), LAGOS, NOW) == "Sun 29 Nov, 10am (tomorrow)"
    assert when(datetime(2026, 12, 4, 23, 59, tzinfo=LAGOS), LAGOS, NOW) == "Fri 4 Dec"
    assert title("CSC 505", "assignment 1") == "CSC 505 Assignment 1" and title("General", "essay") == "Essay"
    assert quote("Use <b>this</b> & that") == "<blockquote>Use &lt;b&gt;this&lt;/b&gt; &amp; that</blockquote>"


def test_new_deadline_leads_with_the_news_then_who_posted_it_where_and_when():
    text = alert("new, and due soon", deadline(), [claim("Ada", TOMORROW, "Due tomorrow by 10am")], LAGOS, NOW, reps=["Ada"])
    assert text == (
        "📌 <b>CSC 505 Assignment 1 is due Sun 29 Nov, 10am (tomorrow)</b>\n\n"
        "Ada (rep) posted this in Class of Weirdos today at 11am:\n"
        "<blockquote>Due tomorrow by 10am</blockquote>\n\n"
        "✅ It's from the rep, so it's confirmed."
    )
    assert "calendar" not in text  # calendar.ics is a file on the computer, not the student's phone calendar


def test_when_it_was_said_reads_like_a_person_would_say_it():
    from homing.agent.messages import said_when

    assert said_when("2026-11-28T15:57:00Z", LAGOS, NOW) == "today at 4:57pm"
    assert said_when("2026-11-27T20:00:00Z", LAGOS, NOW) == "yesterday at 9pm"
    assert said_when("2026-11-23T08:00:00Z", LAGOS, NOW) == "on Mon 23 Nov at 9am"


def test_disputed_shows_each_date_once_and_the_plan():
    claims = [
        claim("JSON", TOMORROW, "due tomorrow by 10am", "unknown", 1, 32),
        claim("Kemi", FRIDAY, "Dr Ade said it's now Friday", "first_hand", 4, 34),
        claim("Tolu", FRIDAY, "he said Friday", "first_hand", 4, 40),
    ]
    text = alert("now disputed", deadline("disputed"), claims, LAGOS, NOW)
    assert text.startswith("⚠️ <b>CSC 505 Assignment 1: two dates going round</b>")
    assert "• <b>Sun 29 Nov, 10am</b>: JSON in Class of Weirdos, no source given" in text
    assert "• <b>Fri 4 Dec</b>: Kemi in Class of Weirdos, was there, 1 other agrees" in text
    assert "👉 <b>Plan for Sun 29 Nov, 10am (tomorrow)</b>, the earliest, until it's settled." in text
    assert "weight" not in text


def test_moved_settled_and_cancelled():
    from homing.agent.messages import FROM_REP, UNCONFIRMED

    moved = alert("date changed", deadline(planning=FRIDAY), [claim("Ada", FRIDAY, "It's Friday now", minute=50)],
                  LAGOS, NOW, before_planning=TOMORROW, reps=["Ada"])
    assert moved.startswith("🔄 <b>CSC 505 Assignment 1 moved to Fri 4 Dec</b> (it was Sun 29 Nov, 10am)\n\n"
                            "Ada (rep) posted this in Class of Weirdos today at 11:50am:")
    assert moved.endswith(FROM_REP)
    settled = alert("settled", deadline(planning=FRIDAY), [claim("Ada", FRIDAY, "Confirmed: Friday")], LAGOS, NOW, reps=["Ada"])
    assert settled.startswith("✅ <b>Settled: CSC 505 Assignment 1 is due Fri 4 Dec</b>")
    was_planning = alert("settled", deadline(planning=FRIDAY), [claim("Ada", FRIDAY, "Friday")], LAGOS, NOW,
                         before_planning=TOMORROW, reps=["Ada"])
    assert was_planning.startswith("✅ <b>Settled: CSC 505 Assignment 1 is due Fri 4 Dec, not Sun 29 Nov, 10am</b>")
    most = alert("settled", deadline(planning=FRIDAY), [claim("Kemi", FRIDAY, "It's Friday")], LAGOS, NOW)
    assert most.startswith("👉 <b>CSC 505 Assignment 1: most now say Fri 4 Dec</b>") and most.endswith(UNCONFIRMED)
    cancelled = alert("cancelled", deadline("cancelled"), [claim("Ada", None, "The test is cancelled")], LAGOS, NOW, reps=["Ada"])
    assert cancelled.startswith("❌ <b>CSC 505 Assignment 1 is cancelled</b>") and cancelled.endswith(FROM_REP)


def test_plain_text_for_the_terminal():
    text = alert("new, and due soon", deadline(), [claim("Ada", TOMORROW, "A & B")], LAGOS, NOW)
    plain = to_plain(text)
    assert "<" not in plain and "  │ A & B" in plain and plain.startswith("📌 CSC 505 Assignment 1 is due")


def test_kit_ready_says_only_whats_useful_and_long_lines_are_cut_at_a_word():
    from homing.agent.replies import kit_ready

    summary = {"scope": "CSC 505: the first test is next week Thursday by 10am, chapters 1 to 4. Dr Ade said process "
                        "scheduling will definitely come out", "files": 1, "pages": 4, "hints": 0, "past_questions": 0,
               "missing": []}
    text = kit_ready("CSC 505 Test", "Thu 3 Dec", True, summary, updated=False, attached=True, case_id=1)
    assert text.startswith("📚 <b>Your CSC 505 Test kit is ready</b> · Thu 3 Dec\n• <b>It covers:</b>")
    assert "• <b>To read:</b> 4 pages from your notes, listed in the kit" in text and text.endswith("Kit attached 📎")
    line = next(l for l in text.splitlines() if l.startswith("• <b>It covers:</b>"))
    assert line.endswith("…") and "proces…" not in line


def test_a_kit_with_nothing_found_says_whats_missing_and_what_to_do():
    from homing.agent.replies import case_stuck

    text = case_stuck("CSC 515 Assignment 2", "Thu 3 Dec, 12pm", "assignment 2", "CSC 515", has_notes=False)
    assert text == (
        "📝 <b>CSC 515 Assignment 2</b> · Thu 3 Dec, 12pm\n\n"
        "I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.\n\n"
        "👉 Ask someone in class who has the question."
    )
    quiz = case_stuck("CSC 515 Quiz", "Fri 4 Dec, 2pm", "quiz", "CSC 515", has_notes=True)
    assert "I couldn't find what the quiz covers in any of your groups.\n" in quiz
    assert quiz.endswith("👉 Ask someone in class what the quiz covers.")
    for noise in ("steps", "try again", "send them"):
        assert noise not in text + quiz
