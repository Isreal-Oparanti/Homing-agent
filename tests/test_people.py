"""Layer 3, who to believe: several reps, trusted classmates, and matching names as people type them."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from homing.agent.deadlines import DeadlineBook
from homing.agent.messages import alert, who
from homing.agent.setup import Guess, guess_official_channels, guess_reps, summary
from homing.privacy import Masker
from homing.records import Message, Sorting
from homing.store.repo import Store
from homing.verify.labels import check_sorting
from homing.verify.people import People, named

NOW = datetime(2026, 11, 28, 10, 0, tzinfo=UTC)
LAGOS = ZoneInfo("Africa/Lagos")


def test_names_match_as_whole_words_whatever_the_phone_saved():
    assert named("Kemi O. 🔥", ["kemi"])
    assert named("ADA (Class Rep)", ["Ada"])
    assert named("Ade Bello", ["ade"]) and not named("Adeola", ["ade"])
    assert not named("Danielle", ["daniel"]) and not named(None, ["x"]) and not named("Kemi", [""])
    people = People.of(["Ada"], ["Kemi", "Ada"])
    assert people.tag("Ada Rep") == " (rep)"  # a rep is never just "trusted"
    assert people.tag("Kemi O.") == " (trusted)" and people.tag("Tolu") == ""
    assert who({"sender": "Kemi O."}, ["Ada"], ["kemi"]) == "Kemi O. (trusted)"


def test_setup_finds_every_rep_who_posts_in_the_official_group(tmp_path):
    store = Store.open(tmp_path / "homing.db")
    n = 0
    for sender, posts in (("Ada Rep", 12), ("Bisi Rep", 5), ("Lecturer Once", 1)):
        for _ in range(posts):
            n += 1
            store.add_message(Message(f"o{n}", "test", "CS Announcements", sender, NOW - timedelta(days=n),
                                      f"Notice {n}"), NOW)
    for i in range(30):
        store.add_message(Message(f"c{i}", "test", "Class chat", ["Tolu", "Kemi", "Femi", "Bayo", "Uche"][i % 5],
                                  NOW - timedelta(hours=i), f"lol {i}"), NOW)
    official = guess_official_channels(store, NOW - timedelta(days=365))
    reps = guess_reps(store, official.value, NOW - timedelta(days=120), official_since=NOW - timedelta(days=365))
    assert reps.value == ["Ada Rep", "Bisi Rep"]  # one post doesn't make the lecturer a rep
    assert not reps.sure and "1 more post regularly in the official group" in reps.why
    guesses = [Guess("timetable", [{"day": "Monday", "start": "10:00", "end": "12:00", "course": "CSC 505",
                                    "venue": "B"}], True, ""),
               Guess("courses", {"sure": ["CSC 505"], "maybe": []}, True, ""), official, reps]
    text, questions = summary(guesses, Masker())
    assert "Class reps: Person 01 and Person 02" in text and "Ada" not in text
    assert questions[0].startswith("Are Person 01 and Person 02 your class reps?")


def claim(store, book, n, sender, text, due, basis="passed_on", minutes=0):
    message = Message(f"m{n}", "test", "Class of Weirdos", sender,
                      datetime(2026, 11, 23, 9, 0, tzinfo=LAGOS) + timedelta(minutes=minutes), text)
    store.add_message(message, NOW)
    sorting = Sorting(message.id, "deadline", "CSC 505", text, due, basis, "neutral", "m")
    return book.consider(message, sorting, check_sorting(sorting, message, tz=LAGOS, known_courses=frozenset({"CSC 505"})))


def weights(store):
    deadline = store.all_deadlines()[0]
    return {c["sender"]: c["weight"] for c in store.claims_for(deadline["id"])}, deadline


def test_a_trusted_classmate_weighs_a_little_more_but_never_like_a_rep(tmp_path):
    store = Store.open(tmp_path / "homing.db")
    store.set_profile("reps", ["Ada"], sure=True)
    store.set_profile("trusted", ["kemi"], sure=True)
    book = DeadlineBook(store, None, type("Clock", (), {"now": lambda self: NOW})(), None, LAGOS)
    claim(store, book, 1, "Tolu", "CSC 505 test is Thursday", "Thursday")
    claim(store, book, 2, "Kemi O.", "CSC 505 test is Friday", "Friday", minutes=5)
    claim(store, book, 3, "Ada", "CSC 505 test is Thursday, confirmed", "Thursday", minutes=10)
    by_sender, deadline = weights(store)
    assert by_sender["Ada"] > by_sender["Kemi O."]  # the rep still outweighs trust
    planning = datetime.fromisoformat(deadline["planning_due_at"].replace("Z", "+00:00")).astimezone(LAGOS)
    assert planning.strftime("%a") == "Thu"
    text = alert("now disputed", store.deadline(deadline["id"]), store.claims_for(deadline["id"]), LAGOS, NOW,
                 reps=["Ada"], trusted=["kemi"])
    assert "Kemi O. (trusted)" in text


def test_trust_adds_one_and_never_backs_a_claim():
    from homing.verify.evidence import Evidence, claim_weights, decide

    when = datetime(2026, 11, 23, 9, 0, tzinfo=UTC)
    plain = Evidence(1, "Tolu", when, when + timedelta(days=3), "passed_on")
    trusted = Evidence(2, "Kemi", when, when + timedelta(days=4), "passed_on", trusted=True)
    _, base = claim_weights([plain, trusted])
    assert base[2] == base[1] + 1
    assert not any(p.backed for p in decide([plain, trusted], when).positions)


def test_reps_typed_by_the_student_match_their_saved_contact_names(tmp_path):
    store = Store.open(tmp_path / "homing.db")
    store.set_profile("reps", ["ada"], sure=True)  # typed in lower case, saved as "ADA Class Rep"
    book = DeadlineBook(store, None, type("Clock", (), {"now": lambda self: NOW})(), None, LAGOS)
    claim(store, book, 1, "ADA Class Rep", "CSC 505 test is Thursday", "Thursday")
    by_sender, _ = weights(store)
    assert by_sender["ADA Class Rep"] >= 3  # counted as the official voice


def test_phone_numbers_match_however_they_are_written():
    assert named("+234 812 345 6789", ["08123456789"])
    assert named("+234 812 345 6789", ["+2348123456789"])
    assert not named("+234 812 345 6780", ["08123456789"])
    assert not named("Kemi", ["08123456789"])
