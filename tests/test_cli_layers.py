"""The commands added in layers 1–5, end to end, from an empty folder with no .env (so no model key)."""

from pathlib import Path

import pytest

from homing.cli import main
from homing.reading.pdf_writer import write_pdf

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture
def empty(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # no .env here, so no model key and no Telegram
    for key in ("MODEL_API_KEY", "TELEGRAM_BOT_TOKEN", "HOMING_STUDENT_TELEGRAM_ID", "HOMING_HOME"):
        monkeypatch.delenv(key, raising=False)
    return tmp_path


def test_library_read_show_and_search_without_a_model(empty, capsys):
    pdf = write_pdf(empty / "CSC505 Week 3 slides.pdf", ["Process scheduling", "Round robin gives each a quantum"])
    assert main(["library", "add", str(pdf), "--notes"]) == 0
    out = capsys.readouterr().out
    assert "2 pages read" in out and "Notes need a model" in out
    assert main(["library", "read"]) == 0 and "Every file is read already" in capsys.readouterr().out
    assert main(["library", "show", "Week 3"]) == 0 and "No notes yet" in capsys.readouterr().out
    assert main(["search", "round robin", "--in", "files"]) == 0
    assert "CSC505 Week 3 slides.pdf, page 2" in capsys.readouterr().out
    assert main(["search", "nothing like this"]) == 1


def test_case_commands_say_plainly_what_they_need(empty, capsys):
    assert main(["case", "list"]) == 0 and "Cases (0)" in capsys.readouterr().out
    assert main(["case", "show", "9"]) == 1 and "No case 9" in capsys.readouterr().out
    assert main(["case", "run", "--all"]) == 1 and "Cases need a model" in capsys.readouterr().out
    assert main(["case", "run", "--all", "--mock"]) == 0 and "No cases to run" in capsys.readouterr().out


def test_the_demo_runs_from_the_recording_and_any_command_can_look_at_it(empty, capsys):
    demo_home = empty / "demo-home"
    assert main(["demo", "--mock", "--class-dir", str(REPO / "demo" / "class"), "--demo-home", str(demo_home)]) == 0
    out = capsys.readouterr().out
    assert "65 recorded model answers loaded" in out and "not in the recording" not in out
    assert "Case 1: ready, 3 run(s)" in out and "🏫 CPE 517 tomorrow may be in Lab 4, not Lab 2" in out
    # Week 3: the question arrives as a photo with no caption, is read, linked, and the kit gets it.
    assert "📝 The CPE 517 Assignment 2 question is out" in out and "What I read from the photo:" in out
    assert "📚 Your CPE 517 Assignment 2 kit is ready" in out
    assert "keep preparing for Fri 4 Dec" in out  # a lone rumour can't reopen the rep's settled date
    assert "💬 The CSC 505 test is on Friday 4 December and is confirmed." in out
    assert main(["--home", str(demo_home), "case", "show", "1", "--kit"]) == 0
    shown = capsys.readouterr().out
    assert "# CSC 505 Test: your study kit" in shown and "Settled." in shown
    # A judge asks the demo's own question afterwards: same answer, no key.
    assert main(["--home", str(demo_home), "ask", "When is the CSC 505 test, and is it confirmed?", "--mock"]) == 0
    assert "Update from Dr Ade: the CSC 505 test has moved to Friday 4 December" in capsys.readouterr().out
    assert main(["demo", "--mock", "--class-dir", str(empty)]) == 1  # no demo class there
    assert "No demo class" in capsys.readouterr().err


def test_the_demo_without_a_key_or_recording_says_what_to_do(empty, capsys):
    assert main(["demo", "--class-dir", str(REPO / "demo" / "class"), "--demo-home", str(empty / "d")]) == 1
    assert "--mock (no key, no cost)" in capsys.readouterr().err
