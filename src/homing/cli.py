"""Command line: `homing <command>`."""

from __future__ import annotations

import argparse
import sys
from collections import Counter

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
    order = stats_command.add_mutually_exclusive_group()
    order.add_argument("--day-first", action="store_true", help="Dates are written day/month/year")
    order.add_argument("--month-first", action="store_true", help="Dates are written month/day/year")
    stats_command.add_argument(
        "--mask-groups", action="store_true", help="Show groups as Group 1, Group 2 and so on"
    )

    args = parser.parse_args(argv)
    if args.command == "stats":
        day_first = True if args.day_first else False if args.month_first else None
        return _stats(args.paths, day_first=day_first, mask_groups=args.mask_groups)
    return 2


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
