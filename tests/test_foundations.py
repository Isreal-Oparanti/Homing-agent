"""S1 foundations: settings, clock, store, trace, kill switch, masking and the schema check."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from homing.audit.killswitch import StopActive, clear_stop, ensure_not_stopped, request_stop
from homing.audit.trace import Trace, read_trace
from homing.clock import FastClock
from homing.config import load_settings
from homing.llm.schemas import validate
from homing.privacy import Masker
from homing.sources.whatsapp import parse_export_text
from homing.store.db import connect, migrate
from homing.store.repo import Store, iso

from tests.test_whatsapp import ANDROID_24H

LAGOS_NOON = datetime(2026, 11, 28, 11, 0, tzinfo=UTC)


def test_settings_from_file_with_environment_winning(tmp_path):
    env = tmp_path / ".env"
    env.write_text("MODEL_SORT=from-file\nMODEL_JUDGE=judge-file\n# comment\nHOMING_TOKEN_BUDGET=5000\n")
    settings = load_settings(env, environ={"MODEL_SORT": "from-env", "HOMING_HOME": str(tmp_path / "h")})
    assert settings.model_sort == "from-env"
    assert settings.model_judge == "judge-file"
    assert settings.token_budget == 5000
    assert settings.db_path == tmp_path / "h" / "homing.db"


def test_fast_clock_runs_fast_and_jumps():
    clock = FastClock(LAGOS_NOON, speed=3600)
    asyncio.run(asyncio.sleep(0.05))
    assert clock.now() - LAGOS_NOON >= timedelta(minutes=2)

    still = FastClock(LAGOS_NOON, speed=0)
    assert still.now() == LAGOS_NOON
    still.jump_to(LAGOS_NOON + timedelta(days=3))
    assert still.now() == LAGOS_NOON + timedelta(days=3)
    still.jump_to(LAGOS_NOON)  # never goes backwards
    assert still.now() == LAGOS_NOON + timedelta(days=3)


def test_fast_clock_refuses_naive_times():
    with pytest.raises(ValueError):
        FastClock(datetime(2026, 11, 28, 11, 0))


def test_store_keeps_each_message_once(tmp_path):
    store = Store.open(tmp_path / "homing.db")
    messages = parse_export_text(ANDROID_24H, "CSC 500L Official", tz=UTC)
    first = [store.add_message(m, seen_at=LAGOS_NOON) for m in messages]
    second = [store.add_message(m, seen_at=LAGOS_NOON) for m in messages]
    assert all(first) and not any(second)
    assert store.message_count() == len(messages)


def test_migrations_run_once(tmp_path):
    from homing.store.db import MIGRATIONS

    conn = connect(tmp_path / "homing.db")
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS)
    migrate(conn)  # a second run changes nothing and doesn't fail
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS)


def test_store_refuses_times_without_a_zone():
    with pytest.raises(ValueError):
        iso(datetime(2026, 11, 28, 11, 0))


def test_trace_writes_numbered_events(tmp_path):
    trace = Trace(tmp_path / "r.jsonl", "r_test", FastClock(LAGOS_NOON))
    trace.emit("run_started", "hello", mode="test")
    trace.emit("message_seen", "stored", message_id="abc")
    trace.close()
    events = read_trace(tmp_path / "r.jsonl")
    assert [e["seq"] for e in events] == [1, 2]
    assert events[0]["t"] == "2026-11-28T11:00:00Z"
    assert events[1]["detail"] == {"message_id": "abc"}


def test_kill_switch_blocks_new_runs_until_cleared(tmp_path):
    stop = tmp_path / "STOP"
    ensure_not_stopped(stop)
    request_stop(stop, "testing")
    with pytest.raises(StopActive):
        ensure_not_stopped(stop)
    assert clear_stop(stop)
    ensure_not_stopped(stop)


def test_masker_round_trip():
    masker = Masker()
    assert masker.add_name("Ada Rep") == "Person 01"
    assert masker.add_name("+234 801 234 5678") == "Person 02"
    text = "Ada Rep said call +234 801 234 5678 or 08012345678 before Friday"
    masked = masker.mask(text)
    assert "Ada" not in masked and "0801" not in masked
    assert masked == "Person 01 said call Person 02 or [number 1] before Friday"
    assert masker.unmask(masked) == text
    assert masker.unmask({"quote": ["Person 01 said", "[number 1]"]}) == {"quote": ["Ada Rep said", "08012345678"]}


def test_schema_check():
    schema = {
        "type": "object",
        "properties": {
            "kind": {"type": "string", "enum": ["deadline", "noise"]},
            "n": {"type": "integer"},
        },
        "required": ["kind", "n"],
        "additionalProperties": False,
    }
    assert validate({"kind": "deadline", "n": 1}, schema) == []
    problems = validate({"kind": "party", "n": True, "extra": 1}, schema)
    assert len(problems) == 3
    assert validate({"kind": "noise"}, schema) == ["$: missing 'n'"]
