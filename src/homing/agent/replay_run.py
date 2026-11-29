"""Replays: past messages through the live pipeline, in time order, on the agent's own clock.

The same Pipeline as a live run (agent/loop.py), so a replay of last semester tests what the
live agent would have done. Used by `homing replay`, `homing drop` and `homing demo`.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from homing.agent import class_updates
from homing.agent import messages as student_messages  # 'messages' is a list in run_replay
from homing.agent.alerts import alert_if_needed
from homing.agent.arrivals import Arrivals
from homing.agent.briefs import run_briefs
from homing.agent.case_desk import CaseDesk
from homing.agent.cases import CaseRunner
from homing.agent.deadlines import Change, DeadlineBook
from homing.agent.loop import Pipeline, RunResult
from homing.audit.killswitch import ensure_not_stopped, wait_for_stop
from homing.audit.trace import Trace, new_run_id
from homing.clock import FastClock
from homing.config import Settings
from homing.llm.gateway import BudgetExceeded, Gateway
from homing.records import Message
from homing.sources.replay import feed, load_messages
from homing.store.repo import Store
from homing.tools.calendar import Calendar
from homing.tools.library import Library


async def run_replay(
    settings: Settings,
    paths: list[str],
    *,
    speed: float = 0.0,
    max_gap_hours: float = 12.0,
    day_first: bool | None = None,
    sort_since: datetime | None = None,
    notifier_factory: Callable[[Store, Trace, FastClock, str], object] | None = None,
    linger_hours: float = 0.0,
    messages: list[Message] | None = None,
    preflags: dict[str, list[str]] | None = None,
    cases: bool = False,
    mock: bool = False,
) -> RunResult:
    """Replay exports (or given messages) in time order. With a notifier, alerts and (when
    speed > 0) briefs go out on the replay's own clock: this is how the demo shows a week
    in a few minutes. With cases (and sorting on), tests and assignments get their cases,
    and the replay waits for queued cases before it ends. mock uses recorded answers only."""
    ensure_not_stopped(settings.stop_file)
    tz = ZoneInfo(settings.timezone)
    if messages is None:
        messages = load_messages(paths, tz=tz, day_first=day_first)
    else:
        messages = sorted(messages, key=lambda m: (m.sent_at, m.channel))
    started_wall = datetime.now(UTC)
    start = messages[0].sent_at - timedelta(minutes=1) if messages else started_wall
    clock = FastClock(start, speed)

    run_id = new_run_id()
    trace_path = settings.traces_dir / f"{run_id}.jsonl"
    store = Store.open(settings.db_path)
    trace = Trace(trace_path, run_id, clock)
    gateway = None
    if sort_since is not None:
        gateway = Gateway(
            base_url=settings.model_base_url,
            api_key=settings.model_api_key,
            store=store,
            trace=trace,
            run_id=run_id,
            token_budget=settings.token_budget,
            mock=mock,
        )
    store.start_run(run_id, started_wall, trace_path)
    trace.emit(
        "run_started",
        f"Replay of {len(paths)} export(s), {len(messages):,} messages",
        mode="replay",
        speed=speed,
        exports=[Path(p).name for p in paths],
        sort_since=sort_since.isoformat() if sort_since else None,
        sort_model=settings.model_sort if sort_since else None,
    )

    book = DeadlineBook(store, trace, clock, Calendar(settings.calendar_path, settings.home, store), tz)
    notifier = notifier_factory(store, trace, clock, run_id) if notifier_factory else None

    async def on_case_change(change: Change) -> None:
        if notifier is not None:
            await alert_if_needed(change, store, notifier, clock, tz)

    desk = None
    if cases and gateway is not None:
        runner = CaseRunner(store, gateway, trace, clock, tz, model=settings.model_judge,
                            library_root=settings.library_dir, book=book, notifier=notifier, on_change=on_case_change)
        desk = CaseDesk(store, runner, clock, trace)

    async def on_change(change: Change) -> None:
        await on_case_change(change)
        if desk is not None:
            desk.notice(change)
            await desk.run_queued()  # inline: the replay waits, so every run takes the same steps

    library = Library(settings.library_dir, store, trace, clock)

    async def take_notes(material_id: int) -> None:
        if gateway is not None:
            await library.take_notes(material_id, gateway, settings.model_judge)

    pipeline = Pipeline(
        store,
        trace,
        clock,
        gateway=gateway,
        sort_model=settings.model_sort,
        sort_since=sort_since,
        tz=tz,
        known_courses=frozenset(store.get_profile("courses", [])),
        book=book,
        on_change=on_change,
    )
    pipeline.preflags = preflags or {}
    pipeline.library = library
    pipeline.note_taker = take_notes

    async def tell_class_update(update: class_updates.ClassUpdate) -> None:
        if notifier is not None:
            await notifier.send(student_messages.class_update(update, tz, clock.now(), reps=store.get_profile("reps", []),
                                                      trusted=store.get_profile("trusted", [])), kind="alert")

    pipeline.on_class_update = tell_class_update
    # The assignment question arriving (text, a file or a photo), as in a live run. Cases run inline.
    arrivals = Arrivals(store, gateway, read_model=settings.model_judge, check_model=settings.model_sort,
                        masker=pipeline.masker, notifier=notifier, desk=desk, library_root=settings.library_dir,
                        tz=tz, clock=clock, trace=trace, after_add=desk.run_queued if desk is not None else None)
    if gateway is not None:
        pipeline.on_new_work = arrivals.tell
        pipeline.on_filed = arrivals.filed
    pipeline.staging = settings.home / "incoming"
    queue: asyncio.Queue[Message | None] = asyncio.Queue(maxsize=500)
    feeder = asyncio.create_task(
        feed(messages, queue, clock, max_gap=timedelta(hours=max_gap_hours), linger=timedelta(hours=linger_hours)),
        name="feed",
    )
    worker = asyncio.create_task(pipeline.run(queue), name="pipeline")
    stopper = asyncio.create_task(wait_for_stop(settings.stop_file), name="kill-switch")
    extra = []
    if notifier is not None and speed > 0:
        extra.append(asyncio.create_task(run_briefs(store, clock, tz, notifier, trace, persist=False), name="briefs"))

    status, reason = "finished", "replay complete"
    try:
        done, _ = await asyncio.wait({worker, stopper}, return_when=asyncio.FIRST_COMPLETED)
        if stopper in done:
            status, reason = "stopped", stopper.result()
        elif isinstance(worker.exception(), BudgetExceeded):
            status, reason = "stopped", f"token budget: {worker.exception()}"
        elif worker.exception() is not None:
            status, reason = "failed", repr(worker.exception())
    finally:
        # Cancel, don't finish: whatever was pending, including a model call, is dropped.
        for task in (feeder, worker, stopper, *extra):
            task.cancel()
        await asyncio.gather(feeder, worker, stopper, *extra, return_exceptions=True)
        if gateway is not None:
            await gateway.aclose()
        trace.emit(
            "run_stopped" if status == "stopped" else f"run_{status}",
            reason,
            stored_new=pipeline.stored_new,
            already_stored=pipeline.already_stored,
            kinds=dict(pipeline.kinds),
            dropped=dict(pipeline.dropped),
            flagged=pipeline.flagged,
        )
        ended_wall = datetime.now(UTC)
        store.end_run(run_id, ended_wall, status, reason)
        trace.close()
        store.close()

    return RunResult(
        run_id=run_id,
        status=status,
        reason=reason,
        messages_read=len(messages),
        stored_new=pipeline.stored_new,
        already_stored=pipeline.already_stored,
        trace_path=trace_path,
        seconds=(ended_wall - started_wall).total_seconds(),
        kinds=dict(pipeline.kinds),
        dropped=dict(pipeline.dropped),
        flagged=pipeline.flagged,
    )
