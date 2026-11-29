"""`homing run`: the live agent on Telegram. See docs/01-architecture.md.

Tasks: poll Telegram, run the pipeline, flush quiet groups, take notes on new files,
run cases for tests and assignments, watch the kill switch.
`/stop` from the student, or `homing stop`, cancels every task mid-step.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from homing.agent import messages, new_info, replies
from homing.agent.alerts import alert_if_needed
from homing.agent.briefs import morning, run_briefs
from homing.agent.case_desk import CaseDesk
from homing.agent.cases import CaseRunner
from homing.agent.deadlines import Change, DeadlineBook
from homing.agent.loop import Pipeline, RunResult
from homing.audit.killswitch import ensure_not_stopped, request_stop, wait_for_stop
from homing.audit.runlock import RunLock
from homing.audit.trace import Trace, new_run_id
from homing.clock import RealClock
from homing.config import Settings
from homing.llm.gateway import BudgetExceeded, Gateway
from homing.records import Message
from homing.sources.telegram import TelegramClient, TelegramError, student_command, to_message
from homing.store.repo import Store
from homing.tools.calendar import Calendar
from homing.tools.library import Library, course_from_name
from homing.tools.notify import Notifier
from homing.verify.policy import GuardBlocked

NOTES_BACKLOG = 10  # at start, notes for at most this many files left un-noted by the last run


async def note_taker(queue: asyncio.Queue[int], library: Library, gateway, model: str, trace: Trace) -> None:
    """New files get checked notes in the background, so polling never waits on the model.
    One file that breaks the notes step is logged and skipped; it never stops the agent."""
    while True:
        material_id = await queue.get()
        try:
            await library.take_notes(material_id, gateway, model)
        except BudgetExceeded:
            raise
        except Exception as error:  # noqa: BLE001
            trace.emit("tool_error", f"notes for file {material_id} failed: {error!r}"[:200], tool="library.notes",
                       material_id=material_id)


class SetupNeeded(Exception):
    pass


async def run_live(
    settings: Settings,
    *,
    telegram_transport: httpx.AsyncBaseTransport | None = None,
    model_transport: httpx.AsyncBaseTransport | None = None,
    poll_timeout: int = 50,
    idle_flush_s: float = 10.0,
    briefs: bool = True,
) -> RunResult:
    ensure_not_stopped(settings.stop_file)
    if not settings.telegram_bot_token or not settings.student_telegram_id:
        raise SetupNeeded("Set TELEGRAM_BOT_TOKEN and HOMING_STUDENT_TELEGRAM_ID in .env first.")
    if not settings.model_api_key and model_transport is None:
        raise SetupNeeded("Set MODEL_API_KEY in .env first.")

    tz = ZoneInfo(settings.timezone)
    clock = RealClock()
    started = clock.now()
    lock = RunLock(settings.home).acquire(started.astimezone(tz))  # a second copy refuses here
    try:
        return await _run(settings, telegram_transport, model_transport, poll_timeout, idle_flush_s, briefs,
                          tz, clock, started)
    finally:
        lock.release()


async def _run(settings, telegram_transport, model_transport, poll_timeout, idle_flush_s, briefs, tz, clock,
               started) -> RunResult:
    run_id = new_run_id()
    trace_path = settings.traces_dir / f"{run_id}.jsonl"
    store = Store.open(settings.db_path)
    trace = Trace(trace_path, run_id, clock)
    store.start_run(run_id, started, trace_path)
    gateway = Gateway(
        base_url=settings.model_base_url,
        api_key=settings.model_api_key,
        store=store,
        trace=trace,
        run_id=run_id,
        token_budget=settings.token_budget,
        transport=model_transport,
    )
    client = TelegramClient(settings.telegram_bot_token, transport=telegram_transport)
    notifier = Notifier(client, settings.student_telegram_id, store, trace, clock, tz, run_id=run_id)
    calendar = Calendar(settings.calendar_path, settings.home, store)
    book = DeadlineBook(store, trace, clock, calendar, tz)
    library = Library(settings.library_dir, store, trace, clock)
    notes_queue: asyncio.Queue[int] = asyncio.Queue()

    async def take_notes() -> None:
        await note_taker(notes_queue, library, gateway, settings.model_judge, trace)

    # Files read but not yet noted when Homing last stopped get their notes now (the newest few).
    for row in store.materials_without_notes()[-NOTES_BACKLOG:]:
        notes_queue.put_nowait(row["id"])

    async def on_change(change: Change) -> None:
        await alert_if_needed(change, store, notifier, clock, tz)
        desk.notice(change)  # open the deadline's case, or run it again with the new facts

    async def on_case_change(change: Change) -> None:
        await alert_if_needed(change, store, notifier, clock, tz)  # the case's own evidence moved the date

    runner = CaseRunner(store, gateway, trace, clock, tz, model=settings.model_judge, library_root=settings.library_dir,
                        book=book, notifier=notifier, on_change=on_case_change)
    desk = CaseDesk(store, runner, clock, trace)
    desk.sweep()  # tests and assignments already due soon get their cases now

    pipeline = Pipeline(
        store,
        trace,
        clock,
        gateway=gateway,
        sort_model=settings.model_sort,
        sort_since=datetime(2000, 1, 1, tzinfo=UTC),
        tz=tz,
        known_courses=frozenset(store.get_profile("courses", [])),
        book=book,
        on_change=on_change,
    )
    async def tell_class_update(update) -> None:
        await notifier.send(messages.class_update(update, tz, clock.now(), reps=store.get_profile("reps", []),
                                                  trusted=store.get_profile("trusted", [])), kind="alert")

    pipeline.on_class_update = tell_class_update
    queue: asyncio.Queue[Message | None] = asyncio.Queue(maxsize=500)
    trace.emit("run_started", "Live on Telegram", mode="live", sort_model=settings.model_sort)

    async def handle_command(command: str) -> None:
        trace.emit("student_command", command)
        if command == "/stop":
            request_stop(settings.stop_file, "/stop from the student on Telegram")
        elif command == "/start":
            await notifier.send(replies.GREETING, kind="reply")
        elif command == "/status":
            await notifier.send(
                replies.status(
                    started, tz, pipeline.stored_new, sum(pipeline.kinds.values()), pipeline.decisions,
                    store.count("deadlines"), store.count("materials"),
                ),
                kind="reply",
            )
        elif command == "/brief":
            await notifier.send(morning(store, clock.now(), tz), kind="brief")

    async def tell_new_work(work: new_info.NewWork) -> None:
        """The assignment question (or a brief, or a test's details) arrived: tell the student, send the file
        itself if it came as one, and give it to the kit."""
        reps, trusted = store.get_profile("reps", []), store.get_profile("trusted", [])
        who = f"{messages.who({'sender': work.message.sender}, reps, trusted)}, {work.message.channel}"
        added = desk.add_work(work.deadline["id"], new_info.note_for(work, who),
                              f"new information arrived from {work.message.sender}")
        trace.emit("new_work", f"{messages.title(work.deadline['course'], work.deadline['item'])}: "
                   f"{'new information' if work.sure else 'might be new information'} from {work.message.channel} "
                   f"({work.why})" + (", added to the kit" if added else ""),
                   message_id=work.message.id, deadline_id=work.deadline["id"], file=bool(work.path),
                   readable=work.readable, added=added, sure=work.sure, lead=work.why)
        if work.sure:
            text = replies.work_out(work, tz, clock.now(), added=added, reps=reps, trusted=trusted)
        else:
            text = replies.maybe_work(work, tz, clock.now(), reps=reps, trusted=trusted)
        if await notifier.send(text, kind="alert") and work.path is not None:
            await notifier.send_document(work.path, root=settings.library_dir,
                                         caption=f"{messages.title(work.deadline['course'], work.deadline['item'])}, "
                                                 f"as {work.message.sender} posted it")

    pipeline.on_new_work = tell_new_work

    async def file_attachments(message: Message) -> None:
        for attachment in message.attachments:
            if not (attachment.location or "").startswith("telegram:") or attachment.kind not in ("document", "image"):
                continue
            name = attachment.display_name or attachment.filename or "file"
            target = settings.home / "incoming" / message.id.replace(":", "_") / Path(name).name
            try:
                path = await client.download(attachment.location.split(":", 1)[1], target)
                course = course_from_name(f"{name} {message.text}")
                filed = library.file(path, display_name=name, course=course, message_id=message.id)
                if filed.status != "repeat" and filed.reading is not None and filed.reading.status == "read":
                    notes_queue.put_nowait(filed.material_id)
                work = await new_info.detect_file(store, message, filed.material_id, name, gateway,
                                                  settings.model_sort, pipeline.masker)
                if work is not None:
                    await tell_new_work(work)
            except BudgetExceeded:
                raise
            except Exception as error:  # noqa: BLE001 - one bad file is logged and skipped; it never stops the agent
                trace.emit("file_failed", f"{type(error).__name__}: {error}"[:300], message_id=message.id, name=name)
            finally:
                # The library keeps its own copy; the downloaded one is only a staging file.
                if target.exists():
                    target.unlink()
                if target.parent.exists() and not any(target.parent.iterdir()):
                    target.parent.rmdir()

    pipeline.after_store = file_attachments

    async def poll() -> None:
        offset = store.get_profile("telegram_offset")
        while True:
            try:
                updates = await client.get_updates(offset, timeout=poll_timeout)
            except (httpx.HTTPError, TelegramError) as error:
                trace.emit("source_error", f"Telegram: {error}")
                await asyncio.sleep(5)
                continue
            for update in updates:
                offset = update["update_id"] + 1
                command = student_command(update, settings.student_telegram_id)
                if command:
                    await handle_command(command)
                    continue
                message = to_message(update)
                if message is None:
                    continue
                await queue.put(message)  # the pipeline stores it, then files its attachments
            if updates:
                store.set_profile("telegram_offset", offset, sure=True)

    tasks = {
        asyncio.create_task(poll(), name="telegram"),
        asyncio.create_task(pipeline.run(queue), name="pipeline"),
        asyncio.create_task(pipeline.flush_idle(idle_flush_s), name="flush-idle"),
        asyncio.create_task(take_notes(), name="notes"),
        asyncio.create_task(desk.work(), name="cases"),
    }
    if briefs:
        tasks.add(asyncio.create_task(run_briefs(store, clock, tz, notifier, trace), name="briefs"))
    stopper = asyncio.create_task(wait_for_stop(settings.stop_file), name="kill-switch")
    status, reason = "finished", ""
    try:
        done, _ = await asyncio.wait(tasks | {stopper}, return_when=asyncio.FIRST_COMPLETED)
        if stopper in done:
            status, reason = "stopped", stopper.result()
        else:
            failed = next(t for t in done)
            error = failed.exception()
            if isinstance(error, BudgetExceeded):
                status, reason = "stopped", f"token budget: {error}"
            else:
                status, reason = "failed", repr(error)
    finally:
        # Cancel, don't finish: a pending model call or poll is dropped.
        for task in tasks | {stopper}:
            task.cancel()
        await asyncio.gather(*tasks, stopper, return_exceptions=True)
        trace.emit(
            "run_stopped" if status == "stopped" else f"run_{status}",
            reason,
            stored_new=pipeline.stored_new,
            kinds=dict(pipeline.kinds),
            decisions=pipeline.decisions,
        )
        if status == "stopped":
            text = replies.BUDGET_STOPPED if reason.startswith("token budget") else replies.STOPPED
            try:
                await notifier.send(text, kind="reply")
            except (httpx.HTTPError, TelegramError):
                pass
        await gateway.aclose()
        await client.aclose()
        ended = datetime.now(UTC)
        store.end_run(run_id, ended, status, reason)
        trace.close()
        store.close()

    return RunResult(
        run_id=run_id,
        status=status,
        reason=reason,
        messages_read=pipeline.stored_new + pipeline.already_stored,
        stored_new=pipeline.stored_new,
        already_stored=pipeline.already_stored,
        trace_path=trace_path,
        seconds=(ended - started).total_seconds(),
        kinds=dict(pipeline.kinds),
        dropped=dict(pipeline.dropped),
        flagged=pipeline.flagged,
    )
