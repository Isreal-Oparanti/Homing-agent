from homing.privacy import Pseudonymizer, mask_numbers
from homing.sources.whatsapp import parse_export_text
from homing.stats import course_codes, summarize

from tests.test_whatsapp import ANDROID_24H


def test_course_codes():
    assert course_codes("CSC 505 test, then csc509 and MTH301") == {"CSC 505", "CSC 509", "MTH 301"}
    assert course_codes("for 200 level students") == set()
    assert course_codes("CSC 500L group") == set()


def test_summary_counts_people_documents_and_codes():
    stats = summarize("CSC 500L Official", parse_export_text(ANDROID_24H, "CSC 500L Official"))
    assert stats.messages == 5  # the system lines and the deleted message don't count
    assert stats.system_lines == 2
    assert stats.deleted == 1
    assert stats.people == 4
    assert stats.attachments["document"] == 1
    assert stats.media_left_out == 2
    # Named in one message's text and in the other message's file name.
    assert stats.course_codes["CSC 505"] == 2


def test_mask_numbers():
    text = "call +234 801 234 5678 or 08012345678, matric 190805012, at 10:00 on 27/11/2026"
    assert mask_numbers(text) == "call [number] or [number], matric 190805012, at 10:00 on 27/11/2026"


def test_pseudonyms_are_stable():
    alias = Pseudonymizer()
    assert alias("Ada") == "Person 01"
    assert alias("Tolu") == "Person 02"
    assert alias("Ada") == "Person 01"
    assert alias(None) is None
