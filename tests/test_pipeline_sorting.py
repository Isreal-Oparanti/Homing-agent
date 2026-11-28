"""The pipeline with sorting on: batches go to the model, every label is checked and saved."""

import asyncio
import json
import sqlite3
from datetime import UTC, datetime

from homing.agent.loop import Pipeline
from homing.audit.trace import Trace, read_trace
from homing.clock import FastClock
from homing.sources.whatsapp import parse_export_text
from homing.store.repo import Store

from tests.test_gateway import FakeModel, make_gateway, reply
from tests.test_whatsapp import ANDROID_24H


def test_pipeline_sorts_checks_and_saves(tmp_path):
    messages = parse_export_text(ANDROID_24H, "CSC 500L Official", tz=UTC)
    people = [m for m in messages if not m.is_system and not m.is_deleted]
    answer = {
        "items": [
            {"n": 1, "kind": "deadline", "course": "CSC505", "quote": "CSC 505 assignment is due Thursday 4 Dec.",
             "due_text": "Thursday 4 Dec", "basis": "passed_on", "direction": "neutral"},
            {"n": 2, "kind": "detail", "course": "", "quote": "the exam was cancelled", "due_text": "",
             "basis": "unknown", "direction": "less_work"},
            {"n": 3, "kind": "material", "course": "CSC 505", "quote": "[document attached: CSC505 Lecture 3.pdf]",
             "due_text": "", "basis": "document", "direction": "neutral"},
        ]
    }
    fake = FakeModel([reply(json.dumps(answer))])
    gateway = make_gateway(tmp_path, fake)
    store = Store.open(tmp_path / "homing.db")
    clock = FastClock(datetime(2026, 11, 27, tzinfo=UTC))
    trace = Trace(tmp_path / "t.jsonl", "r_test", clock)
    pipeline = Pipeline(
        store, trace, clock, gateway=gateway, sort_model="m", sort_since=datetime(2026, 1, 1, tzinfo=UTC), tz=UTC
    )

    async def go():
        queue = asyncio.Queue()
        for m in messages:
            await queue.put(m)
        await queue.put(None)
        await pipeline.run(queue)

    asyncio.run(go())
    trace.close()

    assert len(fake.requests) == 1  # one batch for the whole group
    assert pipeline.kinds == {"deadline": 1, "material": 1}
    assert pipeline.dropped["quote not found in the message"] == 1
    assert pipeline.dropped["the model skipped this message"] == len(people) - 3

    db = sqlite3.connect(tmp_path / "homing.db")
    row = db.execute("SELECT course, verified, fields FROM sortings WHERE message_id = ?", (people[0].id,)).fetchone()
    assert row[0] == "CSC 505" and row[1] == 1
    assert json.loads(row[2])["due_at"].startswith("2026-12-04T23:59")

    events = [e["type"] for e in read_trace(tmp_path / "t.jsonl")]
    assert events.count("sorting") == len(people)
