"""`homing demo`: the made-up class, end to end, in a fresh folder of its own.

Week 1 is replayed first: the files shared in the groups are read and noted, the deadlines
are found, and the CSC 505 test gets a case, which plans, researches and writes the study
kit. Then week 2: the test moves, and the case runs again. Everything is made up
(demo/class/), so nothing real is touched or sent anywhere but the student's terminal
(or their own Telegram, with --notify telegram).

--mock uses the answers recorded from a real run (demo/class/recorded.jsonl), so a judge
needs no key and pays nothing. --record makes that recording, with a real model.
"""

from __future__ import annotations

import asyncio
import json
import shutil
import sys
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from homing.audit.killswitch import StopActive
from homing.config import load_settings
from homing.store.repo import Store

MARKER = ".homing-demo-home"  # only a folder carrying this is ever wiped by `homing demo`
RECORDING = "recorded.jsonl"


def _fresh_home(home: Path) -> str | None:
    """Empty the demo's own folder. Refuses any folder that isn't one `homing demo` made."""
    if home.exists():
        if not (home / MARKER).exists():
            return f"{home} exists and isn't a demo folder, so it's left alone. Pick another with --home."
        shutil.rmtree(home)
    home.mkdir(parents=True)
    (home / MARKER).write_text("Made by `homing demo`. Safe to delete.\n", encoding="utf-8")
    return None


def _meta(recording: Path) -> dict:
    """The models and time zone the recording was made with (its first line)."""
    for line in recording.read_text(encoding="utf-8").splitlines():
        if line.strip():
            return json.loads(line).get("meta", {})
    return {}


def _groups(folder: Path) -> list[str]:
    return [str(p) for p in sorted(folder.iterdir()) if p.is_dir()]


def demo(*, class_dir: str, home: str, mock: bool, record: bool, speed: float, notify: str) -> int:
    from homing.agent.judge import explain
    from homing.agent.loop import run_replay
    from homing.tools.notify import ConsoleNotifier, Notifier
    from homing.verify.people import People

    source = Path(class_dir)
    recording = source / RECORDING
    if not (source / "week1").is_dir():
        print(f"No demo class at {source}. Run from the repo root, or pass --class-dir.", file=sys.stderr)
        return 1
    settings = replace(load_settings(), home=Path(home))
    if mock and not recording.exists():
        print(f"--mock needs {recording}; make it once with --record (needs MODEL_API_KEY).", file=sys.stderr)
        return 1
    if mock:
        # A recorded answer only matches the same model and time zone, whatever this machine's .env says.
        meta = _meta(recording)
        settings = replace(settings, model_sort=meta.get("model_sort", settings.model_sort),
                           model_judge=meta.get("model_judge", settings.model_judge),
                           timezone=meta.get("timezone", settings.timezone))
    if not mock and not settings.model_api_key:
        print("The demo needs a model: set MODEL_API_KEY in .env, or run with --mock (no key, no cost).",
              file=sys.stderr)
        return 1
    if notify == "telegram" and not (settings.telegram_bot_token and settings.student_telegram_id):
        print("--notify telegram needs TELEGRAM_BOT_TOKEN and HOMING_STUDENT_TELEGRAM_ID in .env.", file=sys.stderr)
        return 1
    problem = _fresh_home(settings.home)
    if problem:
        print(problem, file=sys.stderr)
        return 1

    store = Store.open(settings.db_path)
    for key, value in json.loads((source / "profile.json").read_text(encoding="utf-8")).items():
        store.set_profile(key, value, sure=True)
    if mock:
        loaded = 0
        for line in recording.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entry = json.loads(line)
                if "key" in entry:
                    store.cache_put(entry["key"], entry["response"], datetime.now(UTC))
                    loaded += 1
        print(f"Mock mode: {loaded} recorded model answers loaded. No key, no cost.")
    store.close()

    tz = ZoneInfo(settings.timezone)
    runs = []

    async def phase(week: str) -> None:
        client = None
        if notify == "telegram":
            from homing.sources.telegram import TelegramClient

            client = TelegramClient(settings.telegram_bot_token)

        def notifier(store, trace, clock, run_id):
            if client is not None:
                return Notifier(client, settings.student_telegram_id, store, trace, clock, tz, run_id=run_id)
            return ConsoleNotifier(store, trace, clock, tz, run_id=run_id)

        try:
            result = await run_replay(settings, _groups(source / week), speed=speed, notifier_factory=notifier,
                                      sort_since=datetime(2000, 1, 1, tzinfo=UTC), cases=True, mock=mock)
        finally:
            if client is not None:
                await client.aclose()
        runs.append(result)
        print(f"\n— {week}: {result.status} ({result.reason}), {result.messages_read} messages, "
              f"{result.seconds:.0f} s. Trace: {result.trace_path}\n")

    try:
        for week in ("week1", "week2"):
            print(f"\n=== Replaying {week} of the made-up class ===")
            asyncio.run(phase(week))
            if runs[-1].status != "finished":
                break
    except StopActive as stop:
        print(str(stop), file=sys.stderr)
        return 1

    store = Store.open(settings.db_path)
    try:
        people = People.of(store.get_profile("reps", []), store.get_profile("trusted", []))
        print("=== What Homing knows now ===\n")
        for row in store.all_deadlines():
            print(explain(row, store.claims_for(row["id"]), tz, people=people) + "\n")
        for case in store.all_cases():
            print(f"Case {case['id']}: {case['status']}, {case['runs']} run(s), {case['tokens']:,} tokens"
                  + (f"\n  kit: {case['kit_path']}" if case["kit_path"] else ""))
        if record:
            meta = {"meta": {"model_sort": settings.model_sort, "model_judge": settings.model_judge,
                             "timezone": settings.timezone}}
            entries = [{"key": row["cache_key"], "response": json.loads(row["response"])}
                       for row in store._conn.execute("SELECT cache_key, response FROM model_cache ORDER BY created_at")]
            recording.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in [meta, *entries]),
                                 encoding="utf-8")
            print(f"\nRecorded {len(entries)} model answers to {recording} for --mock.")
        print(f"\nNext: homing --home {home} case show 1 --kit   (the case file and the kit)")
        print(f"      homing watch {runs[0].trace_path}   (every step of week 1, as it happened)")
        return 0 if all(r.status == "finished" for r in runs) else 1
    finally:
        store.close()
