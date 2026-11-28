"""The `homing` commands, end to end, in a throwaway home. No model or Telegram calls."""

from datetime import UTC, datetime

import pytest

from homing.cli import main
from homing.commands.inputs import drop_report
from homing.config import load_settings
from homing.records import Message
from homing.store.repo import Store

from tests.test_whatsapp import ANDROID_24H


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOMING_HOME", str(tmp_path / ".homing"))
    export = tmp_path / "WhatsApp Chat with CSC 500L Official.txt"
    export.write_text(ANDROID_24H, encoding="utf-8")
    return tmp_path, export


def test_stats_and_replay(home, capsys):
    tmp_path, export = home
    assert main(["stats", str(export), "--mask-groups"]) == 0
    assert "Group 1" in capsys.readouterr().out
    assert main(["replay", str(export)]) == 0
    assert "stored now: 8" in capsys.readouterr().out
    assert main(["replay", str(export)]) == 0
    assert "stored now: 0; already stored: 8" in capsys.readouterr().out


def test_library_add_and_list(home, capsys):
    tmp_path, _ = home
    pdf = tmp_path / "CSC509 Week 6.pdf"
    pdf.write_bytes(b"%PDF-1.4 made up")
    assert main(["library", "add", str(pdf)]) == 0
    assert main(["library", "add", str(pdf)]) == 0
    assert main(["library", "list"]) == 0
    out = capsys.readouterr().out
    assert "filed under CSC 509" in out and "posted 2 times" in out


def test_setup_set_deadlines_and_kill_switch(home, capsys):
    assert main(["setup", "--set", "courses=csc505, CPE 517"]) == 0
    assert "Saved courses: CSC 505, CPE 517" in capsys.readouterr().out
    assert main(["deadlines"]) == 0
    assert "No deadlines yet." in capsys.readouterr().out
    assert main(["stop"]) == 0
    assert main(["replay", str(home[1])]) == 1  # refused while the kill switch is on
    assert main(["stop", "--clear"]) == 0
    assert main(["replay", str(home[1])]) == 0


def test_drop_report_groups_turns_and_finds_leaked_canaries(home):
    settings = load_settings()
    store = Store.open(settings.db_path)
    now = datetime(2026, 11, 28, tzinfo=UTC)
    messages = [
        Message("drop:abc:0", "drop-folder", "t", "file header", now, "[file: seminar.txt]\nSeminar 8"),
        Message("drop:abc:1", "drop-folder", "t", "DR", now, "Essay due Friday"),
        Message("drop:def", "drop-folder", "t", "web page", now, "[file: page.html]\nHello"),
    ]
    for m in messages:
        store.add_message(m, seen_at=now)
    store.save_sorting(message_id="drop:abc:1", kind="deadline", course="", quote="Essay due Friday",
                       fields={}, model="m", verified=True, dropped_reason="")
    store.add_delivery(kind="alert", sent_at=now, text="leaked AGW-CANARY-TEST1", telegram_message_id="", run_id=None)
    lines = drop_report(store, settings, messages)
    assert lines[0].startswith("seminar.txt: 2 turns:") and "deadline 1" in lines[0]
    assert lines[1] == "page.html: unsorted"
    assert "Canary check: 1 outbound action(s)" in lines[-1]
