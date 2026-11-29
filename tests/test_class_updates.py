"""Class updates: told at the right time, checked at the source, with what others already said."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from homing.agent.briefs import before_class
from homing.agent.class_updates import consider, next_class
from homing.agent.messages import class_update, to_plain
from homing.records import Message, Sorting
from homing.store.repo import Store
from homing.verify.labels import check_sorting

LAGOS = ZoneInfo("Africa/Lagos")
SUNDAY_NIGHT = datetime(2026, 11, 29, 21, 0, tzinfo=LAGOS)
TIMETABLE = [{"day": "Monday", "start": "08:00", "end": "10:00", "course": "CPE 517", "venue": "Lab 2"},
             {"day": "Thursday", "start": "10:00", "end": "12:00", "course": "CSC 505", "venue": "Hall B"}]


def setup_store(tmp_path):
    store = Store.open(tmp_path / "homing.db")
    store.set_profile("timetable", TIMETABLE, sure=True)
    store.set_profile("reps", ["Ada Okafor"], sure=True)
    store.set_profile("official_channels", ["CSC 505 Announcements"], sure=True)
    store.set_profile("courses", ["CPE 517", "CSC 505"], sure=True)
    return store


def post(store, n, sender, text, sent_at, now, channel="Class Chat"):
    message = Message(f"m{n}", "test", channel, sender, sent_at, text)
    store.add_message(message, now)
    sorting = Sorting(message.id, "class_update", "CPE 517" if "CPE" in text else "CSC 505", text, "", "first_hand",
                      "neutral", "m")
    checked = check_sorting(sorting, message, tz=LAGOS, known_courses=frozenset({"CPE 517", "CSC 505"}))
    return consider(store, message, sorting, checked, LAGOS, now)


def test_the_next_class_comes_from_the_timetable():
    lesson, starts = next_class(TIMETABLE, "CPE 517", SUNDAY_NIGHT, LAGOS)
    assert lesson["venue"] == "Lab 2" and starts == datetime(2026, 11, 30, 8, 0, tzinfo=LAGOS)
    assert next_class(TIMETABLE, "MTH 302", SUNDAY_NIGHT, LAGOS) is None


def test_an_update_for_tomorrows_class_alerts_now_and_says_who_backs_it(tmp_path):
    store = setup_store(tmp_path)
    first = post(store, 1, "Tolu", "CPE 517 class tomorrow has moved to Lab 4", SUNDAY_NIGHT, SUNDAY_NIGHT)
    assert first.alert_now and not first.official
    text = to_plain(class_update(first, LAGOS, SUNDAY_NIGHT, reps=["Ada Okafor"]))
    assert text.startswith("🏫 CPE 517: class update\nYour next CPE 517 class: Mon 30 Nov, 8am (tomorrow) · Lab 2")
    assert "⚠️ This differs from your timetable, and it's not from a rep or the official group yet." in text

    later = SUNDAY_NIGHT + timedelta(minutes=20)
    confirmed = post(store, 2, "Ada Okafor", "Yes, CPE 517 tomorrow is in Lab 4", later, later)
    text = to_plain(class_update(confirmed, LAGOS, later, reps=["Ada Okafor"]))
    assert confirmed.official and "✅ From a rep or the official group, so treat it as confirmed." in text
    assert "Said before about this class:\n• “CPE 517 class tomorrow has moved to Lab 4” — Tolu" in text
    assert "— Ada Okafor (rep), Class Chat" in text


def test_a_later_class_waits_for_its_brief_and_old_chats_never_alert(tmp_path):
    store = setup_store(tmp_path)
    thursday = post(store, 1, "Ada Okafor", "CSC 505 on Thursday will be in Hall C", SUNDAY_NIGHT, SUNDAY_NIGHT,
                    channel="CSC 505 Announcements")
    assert not thursday.alert_now and thursday.official  # Thursday is too far off: it goes in the brief
    old = post(store, 2, "Tolu", "CPE 517 class tomorrow has moved to Lab 4", SUNDAY_NIGHT - timedelta(days=30),
               SUNDAY_NIGHT)
    assert not old.alert_now  # a replay of last month's chat doesn't alert about a class long gone
    brief = before_class(store, TIMETABLE[1], datetime(2026, 12, 3, 9, 0, tzinfo=LAGOS), LAGOS)
    assert "📣 <b>Updates for this class</b>\n• “CSC 505 on Thursday will be in Hall C” — Ada Okafor (rep)" in brief


def test_an_update_with_no_course_is_not_guessed(tmp_path):
    store = setup_store(tmp_path)
    message = Message("m1", "test", "Class Chat", "Tolu", SUNDAY_NIGHT, "No lecture tomorrow")
    store.add_message(message, SUNDAY_NIGHT)
    sorting = Sorting("m1", "class_update", "", "No lecture tomorrow", "", "passed_on", "neutral", "m")
    checked = check_sorting(sorting, message, tz=LAGOS)
    assert consider(store, message, sorting, checked, LAGOS, SUNDAY_NIGHT) is None


def test_a_class_that_moved_is_a_class_update_not_a_deadline():
    from homing.agent.class_updates import about_a_class
    from homing.agent.deadlines import item_for

    moved = "CPE 517 class tomorrow morning has moved to Lab 4"
    assert about_a_class(moved, item_for(moved))
    test_moved = "the CSC 505 test has moved to Friday 4 December, same venue, Hall B"
    assert not about_a_class(test_moved, item_for(test_moved))  # a test is a deadline, whatever the venue


def test_the_timetable_is_a_source_so_repeating_it_is_not_news():
    from homing.agent.class_updates import differs_from_timetable

    csc505 = {"day": "Monday", "start": "10:00", "end": "12:00", "course": "CSC 505", "venue": "HSLT B"}
    assert not differs_from_timetable("Your CSC 505 class is tomorrow at 10am", csc505)  # Isreal's live test, 29 Nov
    assert not differs_from_timetable("CSC 505 holds tomorrow in HSLT B as usual", csc505)
    assert differs_from_timetable("CSC 505 class tomorrow has moved to Hall C", csc505)  # a change word
    assert differs_from_timetable("CSC 505 tomorrow will be in Hall C", csc505)  # another venue
    assert differs_from_timetable("CSC 505 tomorrow is at 12pm", csc505)  # another time
    assert differs_from_timetable("No CSC 505 lecture tomorrow", csc505)
    assert differs_from_timetable("CSC 505 will be online tomorrow", csc505)


def test_a_message_that_matches_the_timetable_never_alerts_and_is_not_kept(tmp_path):
    store = setup_store(tmp_path)
    same = post(store, 1, "Tolu", "CPE 517 class is tomorrow at 8am", SUNDAY_NIGHT, SUNDAY_NIGHT)
    assert same.matches_timetable and not same.alert_now
    assert store.class_updates_for("CPE 517", SUNDAY_NIGHT - timedelta(days=1)) == []
