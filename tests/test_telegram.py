"""S7: Telegram parsing, the notify guard, alert rules, and the whole live loop against fakes."""

import asyncio
import json
import time
from datetime import UTC, datetime, timedelta

import httpx

from homing.agent.alerts import why_alert
from homing.agent.deadlines import Change
from homing.agent.live import run_live
from homing.audit.trace import read_trace
from homing.clock import RealClock
from homing.config import load_settings
from homing.sources.telegram import TelegramClient, student_command, to_message
from homing.store.repo import Store
from homing.tools.notify import Notifier
from homing.verify.evidence import Decision

from tests.test_gateway import FakeModel, reply

STUDENT = "42"
NOW = datetime.now(UTC)


def group_update(update_id, text, *, sender="Ada Rep", document=None):
    message = {
        "message_id": update_id,
        "date": int(time.time()),
        "chat": {"id": -100, "type": "supergroup", "title": "Homing test"},
        "from": {"id": 7, "first_name": sender.split()[0], "last_name": " ".join(sender.split()[1:]) or None},
        "text": text,
    }
    if document:
        message["document"] = document
    return {"update_id": update_id, "message": message}


def private_update(update_id, text, user_id=STUDENT):
    return {
        "update_id": update_id,
        "message": {
            "message_id": update_id,
            "date": int(time.time()),
            "chat": {"id": int(user_id), "type": "private"},
            "from": {"id": int(user_id), "first_name": "Isreal"},
            "text": text,
        },
    }


def test_group_messages_become_records_and_private_ones_do_not():
    message = to_message(group_update(1, "CSC 505 test tomorrow", document={"file_id": "F1", "file_name": "CSC505 notes.pdf"}))
    assert message.id == "tg:-100:1" and message.channel == "Homing test" and message.sender == "Ada Rep"
    assert message.attachments[0].kind == "document" and message.attachments[0].location == "telegram:F1"
    assert to_message(private_update(2, "hello")) is None


def test_only_the_student_can_command():
    assert student_command(private_update(1, "/stop"), STUDENT) == "/stop"
    assert student_command(private_update(2, "/stop@homing_agent_bot"), STUDENT) == "/stop"
    assert student_command(private_update(3, "/stop", user_id="99"), STUDENT) is None
    assert student_command(group_update(4, "/stop"), STUDENT) is None


def test_notify_refuses_anyone_but_the_student_and_caps_alerts(tmp_path):
    sent = []

    def telegram(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"ok": True, "result": {"message_id": len(sent)}})

    async def go():
        client = TelegramClient("t", transport=httpx.MockTransport(telegram))
        store = Store.open(tmp_path / "homing.db")
        notifier = Notifier(client, STUDENT, store, None, RealClock(), UTC, alert_cap=2)
        assert not await notifier.send("hi group", chat_id=-100)  # a group: refused
        assert not await notifier.send("hi stranger", chat_id=99)  # someone else: refused
        results = [await notifier.send(f"alert {i}") for i in range(3)]
        await client.aclose()
        return results

    assert asyncio.run(go()) == [True, True, False]  # the third alert today is over the cap
    assert {m["chat_id"] for m in sent} == {STUDENT}


def change(status, planning, before="undated", before_planning=None):
    return Change(1, "CSC 505", "test", before, Decision(status, planning, None, (), {}, ""), before_planning)


def test_alert_rules():
    soon, later = NOW + timedelta(days=1), NOW + timedelta(days=20)
    assert why_alert(change("settled", soon), NOW) == "new, and due soon"
    assert why_alert(change("settled", later), NOW) is None  # waits for a brief
    assert why_alert(change("disputed", soon, "settled", "x"), NOW) == "now disputed"
    assert why_alert(change("settled", soon, "settled", "x"), NOW) == "date changed"
    assert why_alert(change("cancelled", soon, "settled", "x"), NOW) == "cancelled"
    assert why_alert(change("past", NOW - timedelta(days=1)), NOW) is None


def test_live_run_alerts_the_student_answers_status_and_stops(tmp_path):
    sent: list[dict] = []
    polls = {"n": 0}

    async def telegram(request: httpx.Request) -> httpx.Response:
        method = request.url.path.rsplit("/", 1)[-1]
        if method == "getUpdates":
            polls["n"] += 1
            if polls["n"] == 1:
                result = [group_update(1, "CSC 505 test holds tomorrow 10am, come with your calculator"),
                          private_update(2, "/status")]
            elif polls["n"] == 2:
                await asyncio.sleep(2.5)  # give the pipeline time to sort and alert
                result = [private_update(3, "/stop")]
            else:
                await asyncio.sleep(0.5)
                result = []
            return httpx.Response(200, json={"ok": True, "result": result})
        if method == "sendMessage":
            sent.append(json.loads(request.content))
            return httpx.Response(200, json={"ok": True, "result": {"message_id": len(sent)}})
        return httpx.Response(200, json={"ok": True, "result": {}})

    answer = {"items": [{"n": 1, "kind": "deadline", "course": "CSC 505", "quote": "CSC 505 test holds tomorrow 10am",
                         "due_text": "tomorrow 10am", "basis": "passed_on", "direction": "neutral"}]}
    model = FakeModel([reply(json.dumps(answer))])
    settings = load_settings(None, environ={
        "HOMING_HOME": str(tmp_path / ".homing"), "TELEGRAM_BOT_TOKEN": "t",
        "HOMING_STUDENT_TELEGRAM_ID": STUDENT, "MODEL_API_KEY": "k",
    })
    result = asyncio.run(run_live(
        settings,
        telegram_transport=httpx.MockTransport(telegram),
        model_transport=httpx.MockTransport(model),
        poll_timeout=0,
        idle_flush_s=0.2,
    ))

    assert result.status == "stopped" and "/stop" in result.reason
    texts = [m["text"] for m in sent]
    assert all(str(m["chat_id"]) == STUDENT for m in sent)  # nobody else, ever
    assert any(t.startswith("📊 <b>Here's where I am</b>") for t in texts)  # /status
    alert = next(t for t in texts if "New: CSC 505 Test" in t)
    assert alert.startswith("📌 <b>New: CSC 505 Test</b>\nDue <b>")
    assert "(tomorrow)" in alert and "<blockquote>CSC 505 test holds tomorrow 10am</blockquote>" in alert
    assert "On your calendar ✅" in alert and "weight" not in alert
    assert all(m.get("parse_mode") == "HTML" for m in sent)
    assert texts[-1].startswith("🛑 <b>Stopped.</b>")
    types = [e["type"] for e in read_trace(result.trace_path)]
    assert "student_command" in types and "delivery" in types
    # The stop is traced first, then the "Stopped." reply is sent and traced.
    assert types.index("run_stopped") > types.index("student_command") and types[-1] == "delivery"


def test_the_kit_pdf_goes_to_the_student_only_and_only_from_the_library(tmp_path):
    from zoneinfo import ZoneInfo

    from homing.reading.pdf_writer import write_pdf

    sent = []

    def telegram(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, request.headers.get("content-type", ""), request.content))
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 7}})

    store = Store.open(tmp_path / "homing.db")
    client = TelegramClient("t", transport=httpx.MockTransport(telegram))
    notifier = Notifier(client, STUDENT, store, None, RealClock(), ZoneInfo("Africa/Lagos"))
    library = tmp_path / "library"
    kit = write_pdf(library / "CSC 505" / "kits" / "CSC 505 Test kit.pdf", ["When: Thu 3 Dec"])
    outside = write_pdf(tmp_path / "elsewhere.pdf", ["not Homing's"])

    async def go():
        ok = await notifier.send_document(kit, root=library, caption="CSC 505 Test: study kit")
        refused = await notifier.send_document(outside, root=library)
        await client.aclose()
        return ok, refused

    ok, refused = asyncio.run(go())
    assert ok and not refused and len(sent) == 1
    path, kind, body = sent[0]
    assert path.endswith("/sendDocument") and kind.startswith("multipart/form-data")
    assert b'name="chat_id"' in body and STUDENT.encode() in body and b'filename="CSC 505 Test kit.pdf"' in body
    assert store.delivery_texts() == ["[file] CSC 505 Test kit.pdf"]
