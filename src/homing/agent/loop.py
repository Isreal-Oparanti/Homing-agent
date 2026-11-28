"""The run: sources feed a queue, the pipeline takes from it, the kill switch can cancel both.

S1 builds the skeleton. The pipeline only stores messages so far; later slices add
screening, sorting, checking and acting inside handle_message().
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from homing.audit.killswitch import ensure_not_stopped, wait_for_stop
from homing.audit.trace import Trace, new_run_id
from homing.clock import FastClock
from homing.config import Settings
from homing.records import Message
from homing.sources.replay import feed, load_messages
from homing.store.repo import Store


@dataclass(frozen=True)
class RunResult:
    run_id: str
    status: str
    reason: str
    messages_read: int
    stored_new: int
    already_stored: int
    trace_path: Path
    seconds: float


class Pipeline:
    """What happens to each message. One instance per run."""

    def __init__(self, store: Store, trace: Trace, clock: FastClock) -> None:
        self.store = store
        self.trace = trace
        self.clock = clock
        self.stored_new = 0
        self.already_stored = 0

    async def handle_message(self, message: Message) -> None:
        is_new = self.store.add_message(message, seen_at=self.clock.now())
        if is_new:
            self.stored_new += 1
        else:
            self.already_stored += 1
        self.trace.emit(
            "message_seen",
            "stored" if is_new else "already stored",
            message_id=message.id,
            channel=message.channel,
            new=is_new,
        )

    async def run(self, queue: asyncio.Queue[Message | None]) -> None:
        while (message := await queue.get()) is not None:
            await self.handle_message(message)


async def run_replay(
    settings: Settings,
    paths: list[str],
    *,
    speed: float = 0.0,
    max_gap_hours: float = 12.0,
    day_first: bool | None = None,
) -> RunResult:
    ensure_not_stopped(settings.stop_file)
    messages = load_messages(paths, tz=ZoneInfo(settings.timezone), day_first=day_first)
    started_wall = datetime.now(UTC)
    start = messages[0].sent_at - timedelta(minutes=1) if messages else started_wall
    clock = FastClock(start, speed)

    run_id = new_run_id()
    trace_path = settings.traces_dir / f"{run_id}.jsonl"
    store = Store.open(settings.db_path)
    trace = Trace(trace_path, run_id, clock)
    store.start_run(run_id, started_wall, trace_path)
    trace.emit(
        "run_started",
        f"Replay of {len(paths)} export(s), {len(messages):,} messages",
        mode="replay",
        speed=speed,
        exports=[Path(p).name for p in paths],
    )

    pipeline = Pipeline(store, trace, clock)
    queue: asyncio.Queue[Message | None] = asyncio.Queue(maxsize=500)
    feeder = asyncio.create_task(
        feed(messages, queue, clock, max_gap=timedelta(hours=max_gap_hours)), name="feed"
    )
    worker = asyncio.create_task(pipeline.run(queue), name="pipeline")
    stopper = asyncio.create_task(wait_for_stop(settings.stop_file), name="kill-switch")

    status, reason = "finished", "replay complete"
    try:
        done, _ = await asyncio.wait({worker, stopper}, return_when=asyncio.FIRST_COMPLETED)
        if stopper in done:
            status, reason = "stopped", stopper.result()
        elif worker.exception() is not None:
            status, reason = "failed", repr(worker.exception())
    finally:
        # Cancel, don't finish: whatever was pending is dropped.
        for task in (feeder, worker, stopper):
            task.cancel()
        await asyncio.gather(feeder, worker, stopper, return_exceptions=True)
        trace.emit(
            "run_stopped" if status == "stopped" else f"run_{status}",
            reason,
            stored_new=pipeline.stored_new,
            already_stored=pipeline.already_stored,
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
    )
