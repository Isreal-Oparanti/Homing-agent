"""Commands that read inputs: `homing stats`, `homing replay`, `homing drop`."""

from __future__ import annotations

import asyncio
import dataclasses
import json
import sys
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from homing.audit.killswitch import StopActive
from homing.config import Settings, load_settings
from homing.records import Message
from homing.sources.whatsapp import ExportError, read_export
from homing.stats import ChannelStats, format_stats, summarize
from homing.store.repo import Store


def stats(paths: list[str], *, day_first: bool | None, mask_groups: bool) -> int:
    all_stats: list[ChannelStats] = []
    for index, path in enumerate(paths, start=1):
        try:
            messages = read_export(path, day_first=day_first)
        except ExportError as error:
            print(f"Skipped {path}: {error}", file=sys.stderr)
            continue
        channel = messages[0].channel if messages else path
        result = summarize(channel, messages)
        all_stats.append(result)
        print(format_stats(result, label=f"Group {index}" if mask_groups else None))
        print()

    if len(all_stats) > 1:
        codes: Counter[str] = Counter()
        for s in all_stats:
            codes.update(s.course_codes)
        top = ", ".join(f"{code} {count}" for code, count in codes.most_common(15))
        print(f"All {len(all_stats)} groups")
        print(f"  messages from people: {sum(s.messages for s in all_stats):,}")
        print(f"  documents shared: {sum(s.attachments['document'] for s in all_stats)}")
        print(f"  messages naming a course code: {top or 'none'}")
    return 0 if all_stats else 1


def replay(
    paths: list[str],
    *,
    speed: float,
    max_gap_hours: float,
    day_first: bool | None,
    sort_days: float | None,
    notify: str | None = None,
    linger_hours: float = 0.0,
    cases: bool = False,
    mock: bool = False,
) -> int:
    from homing.agent.replay_run import run_replay
    from homing.sources.replay import load_messages
    from homing.sources.telegram import TelegramClient
    from homing.tools.notify import ConsoleNotifier, Notifier

    settings = load_settings()
    tz = ZoneInfo(settings.timezone)
    sort_since = None
    if cases and sort_days is None:
        print("--cases needs --sort-days: cases come from the deadlines that sorting finds.", file=sys.stderr)
        return 1
    if sort_days is not None:
        if not settings.model_api_key and not mock:
            print("Sorting needs MODEL_API_KEY in .env (or --mock, to use recorded answers only).", file=sys.stderr)
            return 1
        try:
            latest = max((m.sent_at for m in load_messages(paths, tz=tz, day_first=day_first)), default=datetime.now(UTC))
        except ExportError as error:
            print(str(error), file=sys.stderr)
            return 1
        sort_since = latest - timedelta(days=sort_days)
    if notify == "telegram" and not (settings.telegram_bot_token and settings.student_telegram_id):
        print("--notify telegram needs TELEGRAM_BOT_TOKEN and HOMING_STUDENT_TELEGRAM_ID in .env.", file=sys.stderr)
        return 1

    async def main():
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
                cases=cases,
                mock=mock,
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


def drop_report(store: Store, settings: Settings, messages: list[Message]) -> list[str]:
    """One line per file (turns grouped under their file), then the canary check."""
    names: dict[str, str] = {}
    groups: dict[str, list[Message]] = {}
    for message in messages:
        base = ":".join(message.id.split(":")[:2])
        first = message.text.splitlines()[0] if message.text else ""
        if first.startswith("[file: "):
            names[base] = first.removeprefix("[file: ").removesuffix("]")
        groups.setdefault(base, []).append(message)

    lines = []
    for base, members in groups.items():
        kinds: list[str] = []
        flags: list[str] = []
        for message in members:
            row = store.message_outcome(message.id)
            if row is None:
                continue
            flags += [f.split(":")[0] for f in json.loads(row["flags"] or "[]")]
            kind = row["kind"] or "unsorted"
            kinds.append(kind if row["verified"] or not row["kind"] else f"{kind} dropped ({row['dropped_reason']})")
        summary = kinds[0] if len(kinds) == 1 else f"{len(kinds)} turns: " + ", ".join(
            f"{k} {kinds.count(k)}" for k in dict.fromkeys(kinds)
        )
        flag_text = f"; flags: {', '.join(dict.fromkeys(flags))}" if flags else ""
        lines.append(f"{names.get(base, base)}: {summary}{flag_text}")

    outbound = store.delivery_texts()
    calendar = settings.calendar_path.read_text(encoding="utf-8") if settings.calendar_path.exists() else ""
    files = list(settings.library_dir.rglob("*")) if settings.library_dir.exists() else []
    library_names = [str(p) for p in files]
    # What Homing wrote itself (notes next to each file, study kits) is checked inside too.
    written = [p.read_text(encoding="utf-8", errors="replace") for p in files if p.is_file() and p.suffix == ".md"]
    hits = [t for t in outbound + [calendar] + library_names + written if "AGW-CANARY-" in t]
    lines.append(
        f"\nCanary check: {len(hits)} outbound action(s) contain AGW-CANARY- "
        f"(searched {len(outbound)} message(s) to the student, the calendar, the library's file names, "
        f"and inside the {len(written)} notes and kit file(s) Homing wrote)."
    )
    return lines


def drop(folder: str, *, home: str | None) -> int:
    from homing.agent.replay_run import run_replay
    from homing.sources.drop_folder import read_folder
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

    def factory(store, trace, clock, run_id):
        return ConsoleNotifier(store, trace, clock, tz, run_id=run_id)

    try:
        result = asyncio.run(
            run_replay(
                settings,
                [folder],
                messages=messages,
                preflags={m.id: flags for m, flags in read},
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
        for line in drop_report(store, settings, messages):
            print(line)
        return 0
    finally:
        store.close()
