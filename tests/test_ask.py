"""Asking Homing: code checks the model's one sentence against the facts it picked. End to end: journeys F1–F4."""

from homing.agent.ask import Fact, _supported, courses_in


def test_a_sentence_naming_anything_not_in_its_facts_is_dropped():
    facts = [Fact("F1", "class_update", 'CSC 505 class update: "Yes, CSC 505 tomorrow is in Hall C". '
                                        "The timetable says Mon 30 Nov, 10am, HSLT B.")]
    assert _supported("CSC 505 tomorrow is in Hall C, not HSLT B.", facts)
    assert not _supported("CSC 505 tomorrow is in Hall D.", facts)  # a venue nobody said
    assert not _supported("CSC 505 starts at 12pm tomorrow.", facts)  # a time nobody said
    assert not _supported("CPE 517 is in Hall C.", facts)  # another course
    assert _supported("It's on Monday at 10am.", facts)  # "Mon 30 Nov, 10am" backs it
    assert not _supported("It's on Friday.", facts)


def test_the_models_fact_ids_are_read_in_any_form(tmp_path):
    """In the demo the model answered rightly but wrote '[F2]', and the answer was thrown away as 'not found'."""
    import asyncio
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from homing.agent.ask import answer
    from homing.store.repo import Store

    store = Store.open(tmp_path / "homing.db")
    store.set_profile("courses", ["CSC 505"], sure=True)
    store.set_profile("timetable", [{"day": "Thursday", "start": "10:00", "end": "12:00", "course": "CSC 505",
                                     "venue": "Hall B"}], sure=True)

    class Model:
        async def complete(self, **_):
            return type("A", (), {"data": {"found": True, "answer": "CSC 505 is in Hall B.", "facts": ["[F1]"]}})()

    lagos = ZoneInfo("Africa/Lagos")
    text = asyncio.run(answer(store, Model(), "m", "where is CSC 505?", datetime(2026, 11, 30, 9, tzinfo=lagos), lagos))
    assert text.startswith("💬 <b>CSC 505 is in Hall B.</b>") and "Your timetable:" in text


def test_the_courses_a_question_is_about():
    known = ["CSC 505", "CPE 517"]
    assert courses_in("where is csc505 tomorrow?", known) == ["CSC 505"]
    assert courses_in("what's due this week?", known) == known  # no course named: all of them
