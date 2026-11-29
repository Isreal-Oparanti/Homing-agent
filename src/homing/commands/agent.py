"""Commands that run or steer the agent: run, setup, deadlines, watch, stop. The library is in library.py."""

from __future__ import annotations

import asyncio
import sys
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from homing.audit.killswitch import StopActive, clear_stop, request_stop
from homing.audit.runlock import AlreadyRunning
from homing.audit.trace import Trace, new_run_id
from homing.clock import RealClock
from homing.config import load_settings
from homing.store.repo import Store
from homing.verify.people import People


def run() -> int:
    from homing.agent.live import SetupNeeded, run_live

    settings = load_settings()
    print("Homing is live on Telegram. Send /stop to the bot, or run `homing stop`, to stop it.")
    try:
        result = asyncio.run(run_live(settings))
    except (StopActive, SetupNeeded, AlreadyRunning) as error:
        print(str(error), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted.")
        return 130
    print(f"Run {result.run_id}: {result.status} ({result.reason})")
    print(f"  new messages: {result.stored_new}; sorted: {sum(result.kinds.values())}; trace: {result.trace_path}")
    return 0 if result.status in ("finished", "stopped") else 1


def setup(images: list[str], *, days: int, sets: list[str], finish_now: bool, mask: bool, people: bool = False) -> int:
    from homing.agent import setup as setup_mod
    from homing.agent.deadlines import DeadlineBook
    from homing.llm.gateway import Gateway, ModelError
    from homing.privacy import Masker
    from homing.tools.calendar import Calendar

    settings = load_settings()
    store = Store.open(settings.db_path)
    run_id = new_run_id()
    trace = Trace(settings.traces_dir / f"{run_id}.jsonl", run_id, RealClock())
    store.start_run(run_id, datetime.now(UTC), trace.path)
    try:
        if sets:
            # Corrections from the student: save exactly what they said, and say so.
            for item in sets:
                key, _, value = item.partition("=")
                key = key.strip()
                values = [v.strip() for v in value.split(",") if v.strip()]
                if key == "courses":
                    values = [setup_mod.normalize_course(v) or v for v in values]
                store.set_profile(key, values, sure=True)
                trace.emit("setup", f"the student set {key}", key=key, count=len(values))
                shown = ", ".join(values) if key not in ("reps", "trusted") or not mask else f"{len(values)} name(s)"
                print(f"Saved {key}: {shown or '(none)'}")
            if any(item.partition("=")[0].strip() in ("reps", "trusted") for item in sets):
                count = DeadlineBook(store, trace, RealClock(), Calendar(settings.calendar_path, settings.home, store),
                                     ZoneInfo(settings.timezone)).rebuild()
                print(f"Deadlines re-weighed from {count} claims with the new reps and trusted classmates.")
        elif people:
            # Re-check who the reps are, after setup: a suggestion only, never an overwrite.
            year = setup_mod.default_since(store, 365)
            official = store.get_profile("official_channels", []) or setup_mod.guess_official_channels(store, year).value
            guess = setup_mod.guess_reps(store, official, setup_mod.default_since(store, days), official_since=year)
            masker = Masker() if mask else None
            names = [masker.add_name(n) if masker else n for n in guess.value]
            print(f"Likely reps, best first: {', '.join(names) or 'nobody stands out'} ({guess.why}).")
            busiest = setup_mod.informants(store, year)
            if busiest:
                print("Who posts the most deadlines, changes and class updates (a rep who never posts in the "
                      "announcements group, or someone you trust, may be here):")
                for person, count in busiest:
                    print(f"  {masker.add_name(person) if masker else person}: {count}")
            current = store.get_profile("reps", [])
            print(f"Saved now: {len(current)} rep(s). To use these: homing setup --set reps=NAME,NAME")
            store.set_profile("reps_suggested", guess.value, sure=False)
            trace.emit("setup", "re-checked the reps", suggested=len(guess.value), saved=len(current))
        elif setup_mod.setup_finished(store):
            print("Setup is already finished, so Homing won't ask again. Use --set to correct something.")
        else:
            since = setup_mod.default_since(store, days)
            timetable = store.get_profile("timetable", [])
            if images:
                if not settings.model_api_key:
                    print("Reading a timetable needs MODEL_API_KEY in .env.", file=sys.stderr)
                    return 1

                async def read() -> list[dict]:
                    gateway = Gateway(base_url=settings.model_base_url, api_key=settings.model_api_key, store=store,
                                      trace=trace, run_id=run_id, token_budget=settings.token_budget)
                    try:
                        return await setup_mod.read_timetable(gateway, settings.model_judge, [Path(p) for p in images])
                    finally:
                        await gateway.aclose()

                try:
                    timetable = asyncio.run(read())
                except ModelError as error:
                    print(f"Couldn't read the timetable: {error}", file=sys.stderr)
            year = setup_mod.default_since(store, max(days, 365))
            official = setup_mod.guess_official_channels(store, year)
            guesses = [
                setup_mod.Guess("timetable", timetable, sure=bool(timetable), why="from the screenshot"),
                setup_mod.guess_courses(store, timetable, since),
                official,
                setup_mod.guess_reps(store, official.value, since, official_since=year),
            ]
            setup_mod.save(store, guesses)
            trace.emit("setup", "worked out the profile", guesses={g.key: g.sure for g in guesses})
            text, _ = setup_mod.summary(guesses, Masker() if mask else None)
            print(text)
        if finish_now:
            setup_mod.finish(store, datetime.now(UTC))
            trace.emit("setup", "setup finished; Homing won't ask the student again")
            count = DeadlineBook(store, trace, RealClock(), Calendar(settings.calendar_path, settings.home, store),
                                 ZoneInfo(settings.timezone)).rebuild()
            print(f"\nSetup finished. Deadlines rebuilt from {count} claims with the rep and courses known.")
        return 0
    finally:
        store.end_run(run_id, datetime.now(UTC), "finished", "setup")
        trace.close()
        store.close()


def deadlines(*, rebuild: bool, evidence: bool, mask: bool) -> int:
    from homing.agent.deadlines import DeadlineBook
    from homing.agent.judge import explain
    from homing.privacy import Masker
    from homing.tools.calendar import Calendar

    settings = load_settings()
    tz = ZoneInfo(settings.timezone)
    store = Store.open(settings.db_path)
    try:
        calendar = Calendar(settings.calendar_path, settings.home, store)
        if rebuild:
            run_id = new_run_id()
            trace = Trace(settings.traces_dir / f"{run_id}.jsonl", run_id, RealClock())
            store.start_run(run_id, datetime.now(UTC), trace.path)
            count = DeadlineBook(store, trace, RealClock(), calendar, tz).rebuild()
            store.end_run(run_id, datetime.now(UTC), "finished", f"rebuilt from {count} claims")
            trace.close()
            print(f"Rebuilt from {count} checked deadline and change labels. Trace: {trace.path}")
        events = calendar.write()
        masker = Masker() if mask else None
        rows = store.all_deadlines()
        if not rows:
            print("No deadlines yet.")
        for row in rows:
            text = explain(row, store.claims_for(row["id"]), tz, masker=masker,
                           people=People.of(store.get_profile("reps", []), store.get_profile("trusted", [])))
            print(text if evidence else text.splitlines()[0] + f"  [{row['status']}, {row['claim_count']} claim(s)]")
            if evidence:
                print()
        print(f"\nCalendar: {settings.calendar_path} ({events} events)")
        return 0
    finally:
        store.close()


def watch(trace: str | None, *, show_all: bool, once: bool) -> int:
    from homing.audit.monitor import latest_trace
    from homing.audit.monitor import watch as follow

    settings = load_settings()
    if trace:
        path = Path(trace)
    else:  # the newest run anywhere: the student's own, or the demo's
        found = [p for p in (latest_trace(settings.traces_dir), latest_trace(DEMO_HOME / "traces")) if p]
        path = max(found, key=lambda p: p.stat().st_mtime) if found else None
    if path is None or not path.exists():
        print("No trace to watch yet. Start a run first (homing run, homing replay, homing drop).")
        return 1
    try:
        follow(path, follow=not once, show_all=show_all)
    except KeyboardInterrupt:
        print("Stopped watching. The agent itself is still running, if it was.")
    return 0


def stop(*, clear: bool) -> int:
    """One action stops everything: the student's agent, and a demo running in its own folder."""
    settings = load_settings()
    files = [settings.stop_file]
    if (DEMO_HOME / ".homing-demo-home").exists() and DEMO_HOME.resolve() != settings.home.resolve():
        files.append(DEMO_HOME / "STOP")
    if clear:
        removed = [clear_stop(path) for path in files]
        print("Kill switch cleared. Runs can start." if any(removed) else "The kill switch wasn't on.")
        return 0
    for path in files:
        request_stop(path)
    print(f"Kill switch on. Any running agent stops within a second. ({', '.join(str(p) for p in files)})")
    return 0


DEMO_HOME = Path(".homing-demo")
