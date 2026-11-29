"""The run: sources feed a queue, the pipeline takes from it, the kill switch can cancel both.

For each message the pipeline: stores it once, screens it for injection, and (when
sorting is on) collects it into a per-group batch. A full batch is sorted by the model,
and every label is checked by code before it's saved. See docs/03-agent-loop.md.
"""

from __future__ import annotations

import asyncio
import dataclasses
import zipfile
import time
from collections import Counter, defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from homing.agent import class_updates
from homing.agent import messages as student_messages  # 'messages' is a list in run_replay
from homing.agent.alerts import alert_if_needed
from homing.agent.briefs import run_briefs
from homing.agent.cases import CaseDesk, CaseRunner
from homing.agent.deadlines import Change, DeadlineBook, item_for
from homing.agent.sort import BATCH_SIZE, sort_batch
from homing.tools.calendar import Calendar
from homing.tools.library import Library, course_from_name, stage_attachment
from homing.verify.policy import GuardBlocked
from homing.audit.killswitch import ensure_not_stopped, wait_for_stop
from homing.audit.trace import Trace, new_run_id
from homing.clock import FastClock
from homing.config import Settings
from homing.llm.gateway import BudgetExceeded, Gateway, ModelError
from homing.privacy import Masker
from homing.records import Message
from homing.sources.replay import feed, load_messages
from homing.store.repo import Store
from homing.verify.injection import screen
from homing.verify.labels import check_sorting


MAX_BATCH_ATTEMPTS = 3  # each attempt is itself up to 4 tries inside the gateway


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
    kinds: dict[str, int] = field(default_factory=dict)
    dropped: dict[str, int] = field(default_factory=dict)
    flagged: int = 0


class Pipeline:
    """What happens to each message. One instance per run."""

    def __init__(
        self,
        store: Store,
        trace: Trace,
        clock: FastClock,
        *,
        gateway: Gateway | None = None,
        sort_model: str = "",
        sort_since: datetime | None = None,
        tz: ZoneInfo | None = None,
        known_courses: frozenset[str] = frozenset(),
        book: DeadlineBook | None = None,
        on_change: Callable[[Change], Awaitable[None]] | None = None,
    ) -> None:
        self.store = store
        self.trace = trace
        self.clock = clock
        self.gateway = gateway
        self.sort_model = sort_model
        self.sort_since = sort_since
        self.tz = tz or ZoneInfo("UTC")
        self.known_courses = known_courses
        self.book = book
        self.on_change = on_change
        self.preflags: dict[str, list[str]] = {}  # how each drop-folder file was read
        self.on_class_update: Callable[[class_updates.ClassUpdate], Awaitable[None]] | None = None
        # Replays file the files an export includes, like a live run files Telegram files.
        self.library: Library | None = None
        self.note_taker: Callable[[int], Awaitable[None]] | None = None
        self.staging: Path | None = None
        self._failed: list[tuple[str, list[Message], int]] = []  # batches to retry
        self._batch_since: dict[str, float] = {}
        self.decisions = 0
        self.masker = Masker()
        self.batches: dict[str, list[Message]] = defaultdict(list)
        self.stored_new = 0
        self.already_stored = 0
        self.flagged = 0
        self.kinds: Counter[str] = Counter()
        self.dropped: Counter[str] = Counter()

    @property
    def sorting_on(self) -> bool:
        return self.gateway is not None and self.sort_since is not None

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
        if message.is_system or message.is_deleted:
            return
        if is_new and self.library is not None:
            await self._file_attachments(message)

        flags = screen(message.text)
        for note in self.preflags.get(message.id, []):
            if note.startswith("hidden_text_content:"):
                flags += [f"hidden_{name}" for name in screen(note.split(":", 1)[1])]
            else:
                flags.append(note)
        flags = list(dict.fromkeys(flags))
        if flags:
            self.flagged += 1
            self.store.set_flags(message.id, flags)
            self.trace.emit(
                "screen_flag",
                "flagged: " + ", ".join(f.split(":")[0] for f in flags),
                message_id=message.id,
                flags=[f[:160] for f in flags],
            )

        if self.sorting_on and message.sent_at >= self.sort_since and not self.store.is_sorted(message.id):
            batch = self.batches[message.channel]
            if not batch:
                self._batch_since[message.channel] = time.monotonic()
            batch.append(message)
            if len(batch) >= BATCH_SIZE:
                await self.flush(message.channel)

    async def _file_attachments(self, message: Message) -> None:
        """File each included document or picture under its course, then take its notes."""
        assert self.library is not None
        for attachment in message.attachments:
            if not attachment.included or not attachment.location or attachment.kind not in ("document", "image"):
                continue
            name = attachment.display_name or attachment.filename or "file"
            try:
                path = stage_attachment(attachment.location, (self.staging or Path(".")) / message.id.replace(":", "_"))
                filed = self.library.file(path, display_name=name, course=course_from_name(f"{name} {message.text}"),
                                          message_id=message.id)
            except (GuardBlocked, OSError, ValueError, KeyError, RuntimeError, zipfile.BadZipFile) as error:
                self.trace.emit("file_failed", str(error)[:200], message_id=message.id, name=name)
                continue
            if filed.status != "repeat" and filed.reading is not None and filed.reading.status == "read" \
                    and self.note_taker is not None:
                await self.note_taker(filed.material_id)

    async def flush_idle(self, idle_s: float = 10.0, every_s: float = 1.0, retry_s: float = 60.0) -> None:
        """Live runs: a group that goes quiet doesn't wait for 20 messages to be sorted,
        and batches the model failed on are retried every retry_s seconds."""
        last_retry = time.monotonic()
        while True:
            await asyncio.sleep(every_s)
            now = time.monotonic()
            for channel, since in list(self._batch_since.items()):
                if self.batches.get(channel) and now - since >= idle_s:
                    await self.flush(channel)
            if self._failed and now - last_retry >= retry_s:
                last_retry = now
                await self.retry_failed()

    async def retry_failed(self) -> None:
        failed, self._failed = self._failed, []
        for channel, batch, attempts in failed:
            await self._sort(channel, batch, attempts + 1)

    async def flush(self, channel: str) -> None:
        batch, self.batches[channel] = self.batches[channel], []
        self._batch_since.pop(channel, None)
        if batch and self.gateway is not None:
            await self._sort(channel, batch, 1)

    async def _sort(self, channel: str, batch: list[Message], attempts: int) -> None:
        assert self.gateway is not None
        try:
            sortings, _ = await sort_batch(
                self.gateway, batch, model=self.sort_model, tz=self.tz, masker=self.masker
            )
        except BudgetExceeded:
            raise
        except ModelError as error:
            # One bad batch doesn't stop the run, and isn't lost: it's retried later,
            # up to MAX_BATCH_ATTEMPTS times, then left unsorted and logged.
            retry = attempts < MAX_BATCH_ATTEMPTS
            if retry:
                self._failed.append((channel, batch, attempts))
            self.trace.emit(
                "sort_failed",
                str(error)[:300],
                channel=channel,
                messages=[m.id for m in batch],
                attempts=attempts,
                will_retry=retry,
            )
            return

        for message, sorting in zip(batch, sortings):
            checked = check_sorting(sorting, message, tz=self.tz, known_courses=self.known_courses)
            fields = {
                "due_text": sorting.due_text,
                "due_at": checked.due_at.isoformat() if checked.due_at else None,
                "due_has_time": checked.due_has_time,
                "basis": sorting.basis,
                "direction": sorting.direction,
                "model_quote": sorting.quote,
                "notes": checked.notes,
            }
            self.store.save_sorting(
                message_id=message.id,
                kind=sorting.kind or "unsorted",
                course=checked.course,
                quote=checked.quote,
                fields=fields,
                model=sorting.model,
                verified=checked.verified,
                dropped_reason=checked.dropped_reason,
            )
            if checked.verified:
                self.kinds[sorting.kind] += 1
                summary = sorting.kind + (f" · {checked.course}" if checked.course else "")
                if checked.due_at:
                    summary += f" · due {checked.due_at:%a %d %b %H:%M}"
            else:
                self.dropped[checked.dropped_reason] += 1
                summary = f"dropped: {checked.dropped_reason}"
            self.trace.emit(
                "sorting",
                summary,
                message_id=message.id,
                kind=sorting.kind,
                course=checked.course,
                verified=checked.verified,
                reason=checked.dropped_reason,
                due_at=fields["due_at"],
                notes=checked.notes,
            )
            routed = sorting
            said = f"{checked.quote}\n{message.text}"
            if sorting.kind == "change" and checked.verified and class_updates.about_a_class(said, item_for(said)):
                # "The class has moved to Lab 4" names no assignment or test: it's about a class, not a deadline.
                routed = dataclasses.replace(sorting, kind="class_update")
                self.trace.emit("rerouted", "a change about a class, not a deadline: kept as a class update",
                                message_id=message.id)
            if self.book is not None and routed.kind != "class_update":
                change = self.book.consider(message, sorting, checked)
                if change is not None:
                    self.decisions += 1
                    if self.on_change is not None:
                        await self.on_change(change)
            update = class_updates.consider(self.store, message, routed, checked, self.tz, self.clock.now())
            if update is not None:
                when = f"{update.starts.astimezone(self.tz):%a %d %b %H:%M}" if update.starts else "no class soon"
                self.trace.emit(
                    "class_update",
                    f"{update.course} class update ({'confirmed' if update.official else 'not confirmed'}), next class "
                    f"{when}: {'alert now' if update.alert_now else 'kept for the brief'}",
                    message_id=message.id, course=update.course, official=update.official, alert_now=update.alert_now,
                )
                if update.alert_now and self.on_class_update is not None:
                    await self.on_class_update(update)

    async def run(self, queue: asyncio.Queue[Message | None]) -> None:
        while (message := await queue.get()) is not None:
            await self.handle_message(message)
        for channel in list(self.batches):
            await self.flush(channel)
        # End of a replay: give failed batches their remaining tries now.
        while self._failed:
            await self.retry_failed()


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
