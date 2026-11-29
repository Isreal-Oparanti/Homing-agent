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


def test_new_deadline():
    text = alert("new, and due soon", deadline(), [claim("Ada", TOMORROW, "Due tomorrow by 10am")], LAGOS, NOW, reps=["Ada"])
    assert text == (
        "📌 <b>New: CSC 505 Assignment 1</b>\n"
        "Due <b>Sun 29 Nov, 10am (tomorrow)</b>\n\n"
        "<blockquote>Due tomorrow by 10am</blockquote>\n"
        "— Ada (rep), Class of Weirdos\n\n"
        "✅ From a rep or the official group, so treat it as confirmed.\n\n"
        "On your calendar ✅"
    )


def test_disputed_shows_each_date_once_and_the_plan():
    claims = [
        claim("JSON", TOMORROW, "due tomorrow by 10am", "unknown", 1, 32),
        claim("Kemi", FRIDAY, "Dr Ade said it's now Friday", "first_hand", 4, 34),
        claim("Tolu", FRIDAY, "he said Friday", "first_hand", 4, 40),
    ]
    text = alert("now disputed", deadline("disputed"), claims, LAGOS, NOW)
    assert text.startswith("⚠️ <b>CSC 505 Assignment 1: two dates going round</b>")
    assert "• <b>Sun 29 Nov, 10am</b>: JSON, no source given" in text
    assert "• <b>Fri 4 Dec</b>: Kemi, was there, 1 other agrees" in text
    assert "👉 <b>Plan for Sun 29 Nov, 10am (tomorrow)</b> for now." in text
    assert "weight" not in text


def test_moved_settled_and_cancelled():
    moved = alert("date changed", deadline(planning=FRIDAY), [claim("Ada", FRIDAY, "It's Friday now", minute=50)],
                  LAGOS, NOW, before_planning=TOMORROW, reps=["Ada"])
    assert moved.startswith("🔄 <b>CSC 505 Assignment 1 has moved</b>\nNow due <b>Fri 4 Dec</b> (was Sun 29 Nov, 10am)")
    settled = alert("settled", deadline(planning=FRIDAY), [claim("Ada", FRIDAY, "Confirmed: Friday")], LAGOS, NOW, reps=["Ada"])
    assert settled.startswith("✅ <b>Settled: CSC 505 Assignment 1 is Fri 4 Dec</b>")
    cancelled = alert("cancelled", deadline("cancelled"), [claim("Ada", None, "The test is cancelled")], LAGOS, NOW, reps=["Ada"])
    assert cancelled.startswith("❌ <b>CSC 505 Assignment 1: cancelled</b>") and "marked cancelled" in cancelled


def test_plain_text_for_the_terminal():
    text = alert("new, and due soon", deadline(), [claim("Ada", TOMORROW, "A & B")], LAGOS, NOW)
    plain = to_plain(text)
    assert "<" not in plain and "  │ A & B" in plain and plain.startswith("📌 New: CSC 505 Assignment 1")


def test_long_kit_lines_are_cut_at_a_word():
    from homing.agent.replies import kit_ready

    summary = {"scope": "CSC 505: the first test is next week Thursday by 10am, chapters 1 to 4. Dr Ade said process "
                        "scheduling will definitely come out", "files": 1, "pages": 4, "hints": 0, "past_questions": 0,
               "missing": []}
    text = kit_ready("CSC 505 Test", "Thu 3 Dec", True, summary, updated=False, attached=True, case_id=1)
    line = next(l for l in text.splitlines() if l.startswith("• <b>On it:</b>"))
    assert line.endswith("…") and "proces…" not in line
