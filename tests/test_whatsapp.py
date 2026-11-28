"""The WhatsApp reader, checked against made-up exports in each format.

No real chats are used here. Every name and number below is invented.
"""

import zipfile
from datetime import datetime

import pytest

from homing.records import AttachmentKind
from homing.sources.whatsapp import (
    ExportError,
    channel_from_filename,
    parse_export_text,
    read_export,
)

ANDROID_24H = """27/11/2026, 09:14 - Messages and calls are end-to-end encrypted. Only people in this chat can read, listen to, or share them. Learn more.
27/11/2026, 09:15 - Ada Rep: CSC 505 assignment is due Thursday 4 Dec.
Submit it at the start of class.
27/11/2026, 09:16 - +234 801 234 5678: Is it the one Dr Ade gave on Monday?
27/11/2026, 09:20 - Tolu: CSC505 Lecture 3.pdf (file attached)
Lecture 3 notes
27/11/2026, 09:21 - Bayo: <Media omitted>
27/11/2026, 09:22 - Bayo: This message was deleted
27/11/2026, 09:23 - Ada Rep: Venue is LT2 <This message was edited>
27/11/2026, 09:24 - Ada Rep changed the subject from "CSC 500L" to "CSC 500L: Official"
"""

IOS = (
    "[27/11/2026, 09:14:02] CSC 500L Official: ‎Messages and calls are end-to-end encrypted.\n"
    "[27/11/2026, 09:15:10] Ada Rep: CSC 505 assignment is due Thursday\n"
    "‎[27/11/2026, 09:20:44] Tolu: ‎<attached: 00000012-CSC505 Lecture 3.pdf>\n"
    "‎[27/11/2026, 09:21:00] Bayo: ‎image omitted\n"
    "‎[27/11/2026, 09:22:00] Bayo: ‎CSC505 Past Questions.pdf • ‎12 pages ‎document omitted\n"
    "[27/11/2026, 21:05:00] ‪Ada Rep‬: see you\n"
)


def test_android_24_hour_export():
    messages = parse_export_text(ANDROID_24H, "CSC 500L Official")
    assert len(messages) == 8

    assert messages[0].is_system and messages[0].sender is None

    rep = messages[1]
    assert rep.sender == "Ada Rep"
    assert rep.sent_at == datetime(2026, 11, 27, 9, 15)
    assert rep.text == "CSC 505 assignment is due Thursday 4 Dec.\nSubmit it at the start of class."

    assert messages[2].sender == "+234 801 234 5678"

    notes = messages[3]
    assert notes.text == "Lecture 3 notes"
    (pdf,) = notes.attachments
    assert pdf.filename == "CSC505 Lecture 3.pdf"
    assert pdf.kind is AttachmentKind.DOCUMENT
    assert not pdf.included

    (left_out,) = messages[4].attachments
    assert left_out.filename is None and not left_out.included
    assert messages[4].text == ""

    assert messages[5].is_deleted and messages[5].text == ""
    assert messages[6].is_edited and messages[6].text == "Venue is LT2"

    renamed = messages[7]
    assert renamed.is_system and renamed.sender is None


def test_android_12_hour_month_first_with_narrow_space():
    text = (
        "11/27/26, 9:15 AM - Ada: Test moved to Friday\n"
        "11/27/26, 1:05 PM - Tolu: ok\n"
        "11/28/26, 12:30 AM - Tolu: late one\n"
        "11/28/26, 12:30 PM - Tolu: noon one\n"
    )
    messages = parse_export_text(text, "Test group")
    assert [m.sent_at for m in messages] == [
        datetime(2026, 11, 27, 9, 15),
        datetime(2026, 11, 27, 13, 5),
        datetime(2026, 11, 28, 0, 30),
        datetime(2026, 11, 28, 12, 30),
    ]


def test_iphone_export():
    messages = parse_export_text(IOS, "CSC 500L Official")
    assert len(messages) == 6

    assert messages[0].is_system and messages[0].sender is None
    assert messages[1].sender == "Ada Rep"

    (pdf,) = messages[2].attachments
    assert pdf.filename == "00000012-CSC505 Lecture 3.pdf"
    assert pdf.display_name == "CSC505 Lecture 3.pdf"
    assert pdf.kind is AttachmentKind.DOCUMENT
    assert messages[2].text == ""

    (image,) = messages[3].attachments
    assert image.kind is AttachmentKind.IMAGE and not image.included

    (past_questions,) = messages[4].attachments
    assert past_questions.display_name == "CSC505 Past Questions.pdf"
    assert past_questions.kind is AttachmentKind.DOCUMENT

    assert messages[5].sender == "Ada Rep"
    assert messages[5].sent_at == datetime(2026, 11, 27, 21, 5, 0)


def test_dates_that_read_either_way_follow_the_hint():
    text = "01/02/2026, 10:00 - Ada: hello\n"
    assert parse_export_text(text, "g")[0].sent_at == datetime(2026, 2, 1, 10, 0)
    assert parse_export_text(text, "g", day_first=False)[0].sent_at == datetime(2026, 1, 2, 10, 0)


def test_line_with_impossible_date_joins_the_message_before():
    text = "27/11/2026, 10:00 - Ada: list:\n45/45/2026, 10:00 - not a real message\n"
    (message,) = parse_export_text(text, "g")
    assert message.text.endswith("45/45/2026, 10:00 - not a real message")


def test_ids_are_stable_and_repeats_get_their_own():
    text = "27/11/2026, 10:00 - Ada: ok\n27/11/2026, 10:00 - Ada: ok\n"
    first = parse_export_text(text, "g")
    second = parse_export_text(text, "g")
    assert [m.id for m in first] == [m.id for m in second]
    assert first[0].id != first[1].id


def test_reads_iphone_zip_with_media(tmp_path):
    archive = tmp_path / "WhatsApp Chat - CSC 500L Official.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("_chat.txt", IOS)
        z.writestr("00000012-CSC505 Lecture 3.pdf", b"%PDF-1.4 made up")
    messages = read_export(archive)
    assert messages[0].channel == "CSC 500L Official"
    (pdf,) = messages[2].attachments
    assert pdf.included
    assert pdf.location.endswith("::00000012-CSC505 Lecture 3.pdf")


def test_reads_android_folder_with_media(tmp_path):
    (tmp_path / "WhatsApp Chat with CSC 505 Notes.txt").write_text(ANDROID_24H, encoding="utf-8")
    (tmp_path / "CSC505 Lecture 3.pdf").write_bytes(b"%PDF-1.4 made up")
    messages = read_export(tmp_path)
    assert messages[0].channel == "CSC 505 Notes"
    (pdf,) = messages[3].attachments
    assert pdf.included and pdf.location == str(tmp_path / "CSC505 Lecture 3.pdf")


def test_folder_with_two_chats_is_refused(tmp_path):
    (tmp_path / "WhatsApp Chat with A.txt").write_text(ANDROID_24H, encoding="utf-8")
    (tmp_path / "WhatsApp Chat with B.txt").write_text(ANDROID_24H, encoding="utf-8")
    with pytest.raises(ExportError):
        read_export(tmp_path)


def test_not_a_zip_is_refused(tmp_path):
    fake = tmp_path / "WhatsApp Chat - X.zip"
    fake.write_bytes(b"not a zip")
    with pytest.raises(ExportError):
        read_export(fake)


@pytest.mark.parametrize(
    ("name", "channel"),
    [
        ("WhatsApp Chat with CSC 505.txt", "CSC 505"),
        ("WhatsApp Chat - CSC 505.zip", "CSC 505"),
        ("WhatsApp Chat with CSC 505 (1).txt", "CSC 505"),
        ("Some other name.txt", "Some other name"),
    ],
)
def test_channel_from_filename(name, channel):
    assert channel_from_filename(name) == channel
