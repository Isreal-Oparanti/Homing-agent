"""The sorter, against a fake model. No network, no key."""

import asyncio
import json
from datetime import UTC

import httpx

from homing.agent.sort import normalize_course, render, sort_batch
from homing.sources.whatsapp import parse_export_text

from tests.test_gateway import FakeModel, make_gateway, reply
from tests.test_whatsapp import ANDROID_24H


def messages():
    return [m for m in parse_export_text(ANDROID_24H, "CSC 500L Official", tz=UTC) if not m.is_system][:4]


def test_normalize_course():
    assert normalize_course("csc505") == "CSC 505"
    assert normalize_course("CSC-505 notes") == "CSC 505"
    assert normalize_course("CSC 505") == "CSC 505"
    assert normalize_course("") == ""
    assert normalize_course("general") == ""


def test_render_shows_files_and_left_out_media():
    batch = messages()
    assert 'n="1" from="Ada Rep"' in render(1, batch[0], UTC)
    assert "[document attached: CSC505 Lecture 3.pdf]" in render(3, batch[2], UTC)
    assert "[media left out of the export]" in render(4, batch[3], UTC)


def test_sort_batch_maps_answers_and_marks_skipped_messages(tmp_path):
    answer = {
        "items": [
            {"n": 1, "kind": "deadline", "course": "csc505", "quote": "Person 01: x", "due_text": "Thursday 4 Dec",
             "basis": "passed_on", "direction": "neutral"},
            {"n": 3, "kind": "material", "course": "CSC505", "quote": "", "due_text": "",
             "basis": "document", "direction": "neutral"},
            {"n": 3, "kind": "noise", "course": "", "quote": "", "due_text": "",
             "basis": "unknown", "direction": "neutral"},
            {"n": 9, "kind": "noise", "course": "", "quote": "", "due_text": "",
             "basis": "unknown", "direction": "neutral"},
        ]
    }
    fake = FakeModel([reply(json.dumps(answer))])
    batch = messages()
    sortings, _ = asyncio.run(sort_batch(make_gateway(tmp_path, fake), batch, model="m", tz=UTC))

    assert [s.kind for s in sortings] == ["deadline", "", "material", ""]
    assert sortings[0].course == "CSC 505"
    assert sortings[0].quote == "Ada Rep: x"  # unmasked back to the real name
    assert [s.missing for s in sortings] == [False, True, False, True]

    sent = json.dumps(fake.requests[0])
    assert "Ada Rep" not in sent and "+234 801" not in sent
