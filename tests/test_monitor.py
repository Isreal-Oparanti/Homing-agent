"""S10: the live view reads the trace as it's written and keeps a running tally."""

import json
import threading
import time

from homing.audit.monitor import Tally, format_event, read_new_lines, watch

EVENTS = [
    {"t": "2026-11-28T10:29:44Z", "run": "r_1", "type": "run_started", "summary": "Live on Telegram", "detail": {}},
    {"t": "2026-11-28T10:29:44Z", "run": "r_1", "type": "message_seen", "summary": "stored", "detail": {}},
    {"t": "2026-11-28T10:29:59Z", "run": "r_1", "type": "model_call", "summary": "sort on spark: answered",
     "detail": {"prompt_tokens": 800, "completion_tokens": 250, "ms": 3500}},
    {"t": "2026-11-28T10:29:59Z", "run": "r_1", "type": "sorting", "summary": "deadline · CSC 505",
     "detail": {"kind": "deadline", "verified": True}},
    {"t": "2026-11-28T10:29:59Z", "run": "r_1", "type": "sorting", "summary": "dropped: quote not found",
     "detail": {"kind": "detail", "verified": False}},
    {"t": "2026-11-28T10:30:00Z", "run": "r_1", "type": "decision", "summary": "CSC 505 test: disputed",
     "detail": {"reason": "The claims are too close to call."}},
    {"t": "2026-11-28T10:30:01Z", "run": "r_1", "type": "tool_call", "summary": "send a alert", "detail": {"tool": "notify.send"}},
    {"t": "2026-11-28T10:30:01Z", "run": "r_1", "type": "guard_blocked", "summary": "Homing only messages the student.",
     "detail": {"tool": "notify.send"}},
    {"t": "2026-11-28T10:30:02Z", "run": "r_1", "type": "delivery", "summary": "alert sent", "detail": {}},
    {"t": "2026-11-28T10:35:14Z", "run": "r_1", "type": "run_stopped", "summary": "/stop from the student", "detail": {}},
]


def write(path, events):
    with path.open("a", encoding="utf-8") as handle:
        for event in events:
            handle.write(json.dumps(event) + "\n")


def test_tally_counts_every_kind_of_step():
    tally = Tally()
    for event in EVENTS:
        tally.add(event)
    assert (tally.messages, tally.decisions, tally.tool_calls, tally.sent, tally.blocked, tally.dropped) == (1, 1, 1, 1, 1, 1)
    assert tally.labels == {"deadline": 1}
    assert tally.tokens_in + tally.tokens_out == 1050 and tally.status == "stopped"
    assert "tokens 1,050" in tally.line() and tally.line().startswith("[stopped]")


def test_format_event_shows_steps_and_reasons_but_only_counts_messages():
    assert format_event(EVENTS[1]) is None
    assert format_event(EVENTS[1], show_all=True).endswith("MESSAGE    stored")
    decision = format_event(EVENTS[5])
    assert "DECIDE" in decision and "why: The claims are too close to call." in decision
    assert format_event(EVENTS[7]).endswith("[notify.send]")


def test_read_new_lines_waits_for_a_half_written_line(tmp_path):
    path = tmp_path / "t.jsonl"
    path.write_text(json.dumps(EVENTS[0]) + "\n" + '{"t": "half', encoding="utf-8")
    events, offset = read_new_lines(path, 0)
    assert len(events) == 1
    with path.open("a", encoding="utf-8") as handle:
        handle.write('-way"}\n')
    more, _ = read_new_lines(path, offset)
    assert more == [{"t": "half-way"}]


def test_watch_follows_a_trace_being_written_until_the_run_ends(tmp_path):
    path = tmp_path / "t.jsonl"
    write(path, EVENTS[:4])
    lines = []

    def finish_later():
        time.sleep(0.4)
        write(path, EVENTS[4:])

    writer = threading.Thread(target=finish_later)
    writer.start()
    tally = watch(path, poll_s=0.05, out=lines.append, stop_after_s=10)
    writer.join()
    assert tally.status == "stopped"
    assert any("STOPPED" in line for line in lines) and lines[-1].startswith("[stopped]")
