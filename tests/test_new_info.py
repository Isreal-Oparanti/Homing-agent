"""New information for open work (the assignment question arriving after the date), and one live run at a time.
The end-to-end versions are journeys C2–C5, C8 and E1 in tests/journeys."""

from datetime import timedelta

import pytest

from homing.agent.new_info import ASKING, INSTRUCTION, find_open_work
from homing.audit.runlock import AlreadyRunning, RunLock
from tests.test_deadlines import MON, post, setup

A3 = "CSC 505 assignment 3 is due Friday by 10am"


def test_the_question_is_told_apart_from_people_asking_for_it():
    question = "CSC 505 Assignment 3: write two pages on deadlock prevention, with examples"
    assert INSTRUCTION.search(question) and not ASKING.search(question)
    for asking in ("who has the CSC 505 assignment question?", "pls send the assignment 3 brief",
                   "abeg has anyone done the assignment"):
        assert ASKING.search(asking), asking
    assert not INSTRUCTION.search("CSC 505 assignment question")  # names it, but isn't it


def test_file_names_are_read_as_words():
    from homing.agent.new_info import WORK_WORDS, name_words
    from homing.tools.library import course_from_name

    words = name_words("CSC515_Assignment3.pdf")
    assert words == "CSC 515 Assignment 3 pdf" and WORK_WORDS.search(words) and course_from_name(words) == "CSC 515"
    assert not WORK_WORDS.search(name_words("Scanned_Doc_2026.pdf"))


def test_new_information_finds_the_one_open_piece_of_work_it_is_about(tmp_path):
    store, book, _, _ = setup(tmp_path)
    post(store, book, "m1", "Ada Rep", MON, A3, A3, "Friday by 10am", "passed_on")
    assert find_open_work(store, "CSC 505", "assignment 3: write two pages")["item"] == "assignment 3"
    assert find_open_work(store, "CSC 505", "the assignment question")["item"] == "assignment 3"  # the only one open
    post(store, book, "m2", "Ada Rep", MON + timedelta(minutes=5), "CSC 505 assignment 4 is due Monday",
         "CSC 505 assignment 4 is due Monday", "Monday", "passed_on")
    assert find_open_work(store, "CSC 505", "the assignment question") is None  # two open: can't tell which
    assert find_open_work(store, "CSC 515", "assignment 3: write two pages") is None  # another course


def test_a_second_live_run_is_refused_and_the_lock_is_released(tmp_path):
    first = RunLock(tmp_path).acquire(MON)
    with pytest.raises(AlreadyRunning, match="already running"):
        RunLock(tmp_path).acquire(MON)
    first.release()
    RunLock(tmp_path).acquire(MON).release()  # free again once the first run ends
