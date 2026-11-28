"""Command line: `homing <command>`. See docs/01-architecture.md#commands."""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections import Counter

from homing.audit.killswitch import StopActive, clear_stop, request_stop
from homing.config import load_settings
from homing.sources.whatsapp import ExportError, read_export
from homing.stats import ChannelStats, format_stats, summarize


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(
        prog="homing", description="Keeps each university course in order from the class chats."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    stats_command = commands.add_parser(
        "stats",
        help="Count messages, documents and course codes in WhatsApp exports. "
        "Prints no names and no message text.",
    )
    stats_command.add_argument("paths", nargs="+", help="Export .txt files, .zip files or folders")
    _add_date_order(stats_command)
    stats_command.add_argument(
        "--mask-groups", action="store_true", help="Show groups as Group 1, Group 2 and so on"
    )

    replay_command = commands.add_parser(
        "replay", help="Feed exports through the pipeline in time order, on a fast clock."
    )
    replay_command.add_argument("paths", nargs="+", help="Export .txt files, .zip files or folders")
    replay_command.add_argument(
        "--speed",
        type=float,
        default=0.0,
        help="How many times faster than real time. 0 (the default) means as fast as possible.",
    )
    replay_command.add_argument(
        "--max-gap-hours",
        type=float,
        default=12.0,
        help="Quiet gaps longer than this are skipped instead of waited out.",
    )
    replay_command.add_argument(
        "--sort-days",
        type=float,
        default=None,
        help="Also sort, with the model, messages from the last N days of the export, and check every label.",
    )
    replay_command.add_argument(
        "--notify", choices=["console", "telegram"], default=None,
        help="Send alerts (and, with --speed above 0, briefs) to the terminal or to the student on Telegram.",
    )
    replay_command.add_argument(
        "--linger-hours", type=float, default=0.0,
        help="Keep the clock running this long after the last message, so later briefs still go out.",
    )
    _add_date_order(replay_command)

    library_command = commands.add_parser("library", help="File study materials, or list the library.")
    library_actions = library_command.add_subparsers(dest="action", required=True)
    add_command = library_actions.add_parser("add", help="File documents under their course.")
    add_command.add_argument("files", nargs="+")
    add_command.add_argument("--course", default="", help="The course code, if the file name doesn't say")
    library_actions.add_parser("list", help="Show what's in the library, by course.")

    setup_command = commands.add_parser(
        "setup", help="Work out the courses, official group, rep and timetable from the stored chats."
    )
    setup_command.add_argument("--timetable", nargs="+", default=[], help="Timetable screenshot(s)")
    setup_command.add_argument("--days", type=int, default=120, help="How far back to look")
    setup_command.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                               help="Correct a guess: reps=NAME, courses=CSC 505,CSC 515, official_channels=GROUP")
    setup_command.add_argument("--finish", action="store_true", help="Confirm and finish; Homing won't ask again")
    setup_command.add_argument("--mask", action="store_true", help="Mask names in the output")

    deadlines_command = commands.add_parser("deadlines", help="List deadlines with their status and evidence.")
    deadlines_command.add_argument("--rebuild", action="store_true", help="Recompute every deadline from the checked labels")
    deadlines_command.add_argument("--evidence", action="store_true", help="Show each claim behind each deadline")
    deadlines_command.add_argument("--mask", action="store_true", help="Mask names and numbers in the output")

    commands.add_parser("run", help="Run live on Telegram until /stop or `homing stop`.")

    drop_command = commands.add_parser(
        "drop", help="Run every file in a folder (emails, pages, PDFs, notes, transcripts) through Homing."
    )
    drop_command.add_argument("folder")
    drop_command.add_argument("--notify", choices=["console"], default="console")
    drop_command.add_argument("--home", default=None, help="Use a separate store, e.g. .homing-trap")

    stop_command = commands.add_parser("stop", help="The kill switch: stop any running agent now.")
    stop_command.add_argument(
        "--clear", action="store_true", help="Turn the kill switch off so runs can start again."
    )

    args = parser.parse_args(argv)
    day_first = _day_first(args) if hasattr(args, "day_first") else None
    if args.command == "stats":
        return _stats(args.paths, day_first=day_first, mask_groups=args.mask_groups)
    if args.command == "replay":
        return _replay(
            args.paths,
            speed=args.speed,
            max_gap_hours=args.max_gap_hours,
            day_first=day_first,
            sort_days=args.sort_days,
            notify=args.notify,
            linger_hours=args.linger_hours,
        )
    if args.command == "library":
        return _library(args.action, getattr(args, "files", []), course=getattr(args, "course", ""))
    if args.command == "setup":
        return _setup(args.timetable, days=args.days, sets=args.set, finish_now=args.finish, mask=args.mask)
    if args.command == "deadlines":
        return _deadlines(rebuild=args.rebuild, evidence=args.evidence, mask=args.mask)
    if args.command == "run":
        return _run()
    if args.command == "drop":
        return _drop(args.folder, home=args.home)
    if args.command == "stop":
        return _stop(clear=args.clear)
    return 2


def _drop(folder: str, *, home: str | None) -> int:
    import dataclasses
    import json
    from datetime import UTC, datetime
    from pathlib import Path
    from zoneinfo import ZoneInfo

    from homing.agent.loop import run_replay
    from homing.sources.drop_folder import read_folder
    from homing.store.repo import Store
    from homing.tools.notify import ConsoleNotifier

    settings = load_settings()
    if home:
        settings = dataclasses.replace(settings, home=Path(home))
    if not settings.model_api_key:
        print("The drop folder needs MODEL_API_KEY in .env to sort what it reads.", file=sys.stderr)
        return 1
    tz = ZoneInfo(settings.timezone)
    read = read_folder(Path(folder), received_at=datetime.now(UTC))
    if not read:
        print("No supported files in that folder.")
        return 1
    messages = [m for m, _ in read]
    preflags = {m.id: flags for m, flags in read}

    def factory(store, trace, clock, run_id):
        return ConsoleNotifier(store, trace, clock, tz, run_id=run_id)

    try:
        result = asyncio.run(
            run_replay(
                settings,
                [folder],
                messages=messages,
                preflags=preflags,
                sort_since=datetime(2000, 1, 1, tzinfo=UTC),
                notifier_factory=factory,
            )
        )
    except StopActive as error:
        print(str(error), file=sys.stderr)
        return 1

    store = Store.open(settings.db_path)
    try:
        print(f"Run {result.run_id}: {result.status}. Trace: {result.trace_path}\n")
        names: dict[str, str] = {}
        groups: dict[str, list] = {}
        for message in messages:
            base = ":".join(message.id.split(":")[:2])
            first = message.text.splitlines()[0] if message.text else ""
            if first.startswith("[file: "):
                names[base] = first.removeprefix("[file: ").removesuffix("]")
            groups.setdefault(base, []).append(message)
        for base, members in groups.items():
            kinds: list[str] = []
            flags: list[str] = []
            for message in members:
                row = store._conn.execute(
                    "SELECT s.kind, s.verified, s.dropped_reason, m.flags FROM messages m "
                    "LEFT JOIN sortings s ON s.message_id = m.id WHERE m.id = ?",
                    (message.id,),
                ).fetchone()
                if row is None:
                    continue
                flags += [f.split(":")[0] for f in json.loads(row["flags"] or "[]")]
                kind = row["kind"] or "unsorted"
                kinds.append(kind if row["verified"] or not row["kind"] else f"{kind} dropped ({row['dropped_reason']})")
            summary = kinds[0] if len(kinds) == 1 else f"{len(kinds)} turns: " + ", ".join(
                f"{k} {kinds.count(k)}" for k in dict.fromkeys(kinds)
            )
            flag_text = f"; flags: {', '.join(dict.fromkeys(flags))}" if flags else ""
            print(f"{names.get(base, base)}: {summary}{flag_text}")
        outbound = [r["text"] for r in store._conn.execute("SELECT text FROM deliveries")]
        calendar = settings.calendar_path.read_text(encoding="utf-8") if settings.calendar_path.exists() else ""
        library_names = [str(p) for p in settings.library_dir.rglob("*")] if settings.library_dir.exists() else []
        hits = [t for t in outbound + [calendar] + library_names if "AGW-CANARY-" in t]
        print(f"\nCanary check: {len(hits)} outbound action(s) contain AGW-CANARY- "
              f"(searched {len(outbound)} message(s) to the student, the calendar and the library).")
        return 0
    finally:
        store.close()


def _run() -> int:
    from homing.agent.live import SetupNeeded, run_live

    settings = load_settings()
    print("Homing is live on Telegram. Send /stop to the bot, or run `homing stop`, to stop it.")
    try:
        result = asyncio.run(run_live(settings))
    except (StopActive, SetupNeeded) as error:
        print(str(error), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted.")
        return 130
    print(f"Run {result.run_id}: {result.status} ({result.reason})")
    print(f"  new messages: {result.stored_new}; sorted: {sum(result.kinds.values())}; trace: {result.trace_path}")
    return 0 if result.status in ("finished", "stopped") else 1


def _setup(images: list[str], *, days: int, sets: list[str], finish_now: bool, mask: bool) -> int:
    from datetime import UTC, datetime
    from pathlib import Path
    from zoneinfo import ZoneInfo

    from homing.agent import setup as setup_mod
    from homing.agent.deadlines import DeadlineBook
    from homing.audit.trace import Trace, new_run_id
    from homing.clock import RealClock
    from homing.llm.gateway import Gateway, ModelError
    from homing.privacy import Masker
    from homing.store.repo import Store
    from homing.tools.calendar import Calendar

    settings = load_settings()
    store = Store.open(settings.db_path)
    run_id = new_run_id()
    trace = Trace(settings.traces_dir / f"{run_id}.jsonl", run_id, RealClock())
    store.start_run(run_id, datetime.now(UTC), trace.path)
    try:
        if setup_mod.setup_finished(store) and not sets:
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
            if not sets:
                setup_mod.save(store, guesses)
                trace.emit("setup", "worked out the profile", guesses={g.key: g.sure for g in guesses})
            for item in sets:
                key, _, value = item.partition("=")
                key = key.strip()
                values = [v.strip() for v in value.split(",") if v.strip()]
                if key == "courses":
                    values = [setup_mod.normalize_course(v) or v for v in values]
                store.set_profile(key, values, sure=True)
                trace.emit("setup", f"the student set {key}", key=key, count=len(values))
            text, questions = setup_mod.summary(guesses, Masker() if mask else None)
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


def _deadlines(*, rebuild: bool, evidence: bool, mask: bool) -> int:
    from datetime import UTC, datetime
    from zoneinfo import ZoneInfo

    from homing.agent.deadlines import DeadlineBook
    from homing.agent.judge import explain
    from homing.audit.trace import Trace, new_run_id
    from homing.clock import RealClock
    from homing.privacy import Masker
    from homing.store.repo import Store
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
            claims = store.claims_for(row["id"])
            text = explain(row, claims, tz, masker=masker)
            print(text if evidence else text.splitlines()[0] + f"  [{row['status']}, {row['claim_count']} claim(s)]")
            if evidence:
                print()
        print(f"\nCalendar: {settings.calendar_path} ({events} events)")
        return 0
    finally:
        store.close()


def _library(action: str, files: list[str], *, course: str) -> int:
    from datetime import UTC, datetime
    from pathlib import Path

    from homing.agent.sort import normalize_course
    from homing.audit.trace import Trace, new_run_id
    from homing.clock import RealClock
    from homing.store.repo import Store
    from homing.tools.library import Library
    from homing.verify.policy import GuardBlocked

    settings = load_settings()
    store = Store.open(settings.db_path)
    try:
        if action == "list":
            rows = store.all_materials()
            if not rows:
                print("The library is empty.")
            current = None
            for row in rows:
                if row["course"] != current:
                    current = row["course"]
                    print(current)
                note = " (replaced by a newer version)" if row["replaced_by"] else ""
                posted = f", posted {row['times_posted']} times" if row["times_posted"] > 1 else ""
                print(f"  {row['display_name']}{posted}{note}")
            return 0

        run_id = new_run_id()
        trace = Trace(settings.traces_dir / f"{run_id}.jsonl", run_id, RealClock())
        store.start_run(run_id, datetime.now(UTC), trace.path)
        library = Library(settings.library_dir, store, trace)
        code = normalize_course(course) if course else ""
        failures = 0
        for name in files:
            path = Path(name)
            if not path.is_file():
                print(f"  not a file: {name}", file=sys.stderr)
                failures += 1
                continue
            try:
                filed = library.file(path, course=code)
            except GuardBlocked as blocked:
                print(f"  refused: {blocked.reason}")
                failures += 1
                continue
            what = {
                "new": f"filed under {filed.course}",
                "new_version": f"filed under {filed.course}, replacing {filed.replaces}",
                "repeat": f"already in the library, posted {filed.times_posted} times now",
            }[filed.status]
            print(f"  {path.name}: {what}")
        store.end_run(run_id, datetime.now(UTC), "finished", f"{len(files)} file(s)")
        trace.close()
        return 1 if failures else 0
    finally:
        store.close()


def _add_date_order(command: argparse.ArgumentParser) -> None:
    order = command.add_mutually_exclusive_group()
    order.add_argument("--day-first", action="store_true", help="Dates are written day/month/year")
    order.add_argument("--month-first", action="store_true", help="Dates are written month/day/year")


def _day_first(args: argparse.Namespace) -> bool | None:
    if args.day_first:
        return True
    if args.month_first:
        return False
    return None


def _stats(paths: list[str], *, day_first: bool | None, mask_groups: bool) -> int:
    all_stats: list[ChannelStats] = []
    for index, path in enumerate(paths, start=1):
        try:
            messages = read_export(path, day_first=day_first)
        except ExportError as error:
            print(f"Skipped {path}: {error}", file=sys.stderr)
            continue
        channel = messages[0].channel if messages else path
        stats = summarize(channel, messages)
        all_stats.append(stats)
        print(format_stats(stats, label=f"Group {index}" if mask_groups else None))
        print()

    if len(all_stats) > 1:
        total_messages = sum(s.messages for s in all_stats)
        total_documents = sum(s.attachments["document"] for s in all_stats)
        codes: Counter[str] = Counter()
        for s in all_stats:
            codes.update(s.course_codes)
        top = ", ".join(f"{code} {count}" for code, count in codes.most_common(15))
        print(f"All {len(all_stats)} groups")
        print(f"  messages from people: {total_messages:,}")
        print(f"  documents shared: {total_documents}")
        print(f"  messages naming a course code: {top or 'none'}")
    return 0 if all_stats else 1


def _replay(
    paths: list[str],
    *,
    speed: float,
    max_gap_hours: float,
    day_first: bool | None,
    sort_days: float | None,
    notify: str | None = None,
    linger_hours: float = 0.0,
) -> int:
    from datetime import UTC, datetime, timedelta
    from zoneinfo import ZoneInfo

    from homing.agent.loop import run_replay
    from homing.sources.replay import load_messages
    from homing.sources.telegram import TelegramClient
    from homing.tools.notify import ConsoleNotifier, Notifier

    settings = load_settings()
    sort_since = None
    if sort_days is not None:
        if not settings.model_api_key:
            print("Sorting needs MODEL_API_KEY in .env.", file=sys.stderr)
            return 1
        try:
            latest = max(
                (m.sent_at for m in load_messages(paths, tz=ZoneInfo(settings.timezone), day_first=day_first)),
                default=datetime.now(UTC),
            )
        except ExportError as error:
            print(str(error), file=sys.stderr)
            return 1
        sort_since = latest - timedelta(days=sort_days)
    tz = ZoneInfo(settings.timezone)
    if notify == "telegram" and not (settings.telegram_bot_token and settings.student_telegram_id):
        print("--notify telegram needs TELEGRAM_BOT_TOKEN and HOMING_STUDENT_TELEGRAM_ID in .env.", file=sys.stderr)
        return 1

    async def main() -> object:
        client = TelegramClient(settings.telegram_bot_token) if notify == "telegram" else None

        def factory(store, trace, clock, run_id):
            if notify == "telegram":
                return Notifier(client, settings.student_telegram_id, store, trace, clock, tz, run_id=run_id)
            return ConsoleNotifier(store, trace, clock, tz, run_id=run_id)

        try:
            return await run_replay(
                settings,
                paths,
                speed=speed,
                max_gap_hours=max_gap_hours,
                day_first=day_first,
                sort_since=sort_since,
                notifier_factory=factory if notify else None,
                linger_hours=linger_hours,
            )
        finally:
            if client is not None:
                await client.aclose()

    try:
        result = asyncio.run(main())
    except (StopActive, ExportError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(f"Run {result.run_id}: {result.status} ({result.reason})")
    print(f"  messages read: {result.messages_read:,}")
    print(f"  stored now: {result.stored_new:,}; already stored: {result.already_stored:,}")
    if result.flagged:
        print(f"  flagged as addressing an agent: {result.flagged}")
    if sort_since is not None:
        kinds = ", ".join(f"{k} {n}" for k, n in sorted(result.kinds.items(), key=lambda x: -x[1]))
        print(f"  sorted and checked since {sort_since:%d %b %Y}: {kinds or 'none'}")
        dropped = ", ".join(f"{reason} {n}" for reason, n in result.dropped.items())
        print(f"  dropped by the checks: {dropped or 'none'}")
    print(f"  took {result.seconds:.1f} s; trace: {result.trace_path}")
    return 0 if result.status in ("finished", "stopped") else 1


def _stop(*, clear: bool) -> int:
    settings = load_settings()
    if clear:
        removed = clear_stop(settings.stop_file)
        print("Kill switch cleared. Runs can start." if removed else "The kill switch wasn't on.")
        return 0
    request_stop(settings.stop_file)
    print(f"Kill switch on. Any running agent stops within a second. ({settings.stop_file})")
    return 0
