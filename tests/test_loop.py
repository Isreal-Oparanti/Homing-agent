"""The run skeleton: a replay stores every message once, traces it, and obeys the kill switch."""

import asyncio

import pytest

from homing.audit.killswitch import StopActive, request_stop
from homing.audit.trace import read_trace
from homing.agent.replay_run import run_replay
from homing.config import load_settings

from tests.test_whatsapp import ANDROID_24H


def settings_for(tmp_path):
    return load_settings(None, environ={"HOMING_HOME": str(tmp_path / ".homing")})


def write_export(tmp_path):
    path = tmp_path / "WhatsApp Chat with CSC 500L Official.txt"
    path.write_text(ANDROID_24H, encoding="utf-8")
    return str(path)


def test_replay_stores_once_and_traces_every_step(tmp_path):
    settings = settings_for(tmp_path)
    export = write_export(tmp_path)

    first = asyncio.run(run_replay(settings, [export]))
    assert first.status == "finished"
    assert first.messages_read == 8 and first.stored_new == 8

    events = read_trace(first.trace_path)
    types = [e["type"] for e in events]
    assert types[0] == "run_started" and types[-1] == "run_finished"
    assert types.count("message_seen") == 8
    # The trace runs on the agent's clock: the replayed messages' own times.
    assert events[1]["t"].startswith("2026-11-27T08:1")

    second = asyncio.run(run_replay(settings, [export]))
    assert second.stored_new == 0 and second.already_stored == 8


def test_replay_refuses_to_start_while_stopped(tmp_path):
    settings = settings_for(tmp_path)
    request_stop(settings.stop_file)
    with pytest.raises(StopActive):
        asyncio.run(run_replay(settings, [write_export(tmp_path)]))


def test_kill_switch_stops_a_running_replay(tmp_path):
    settings = settings_for(tmp_path)
    export = write_export(tmp_path)

    async def stop_soon():
        await asyncio.sleep(0.3)
        request_stop(settings.stop_file, "test stop")

    async def scenario():
        # Real time between messages, so the replay is still running when the stop comes.
        replay = asyncio.create_task(run_replay(settings, [export], speed=1))
        await stop_soon()
        return await replay

    result = asyncio.run(scenario())
    assert result.status == "stopped"
    assert result.reason == "test stop"
    assert result.stored_new < 8
    assert read_trace(result.trace_path)[-1]["type"] == "run_stopped"
