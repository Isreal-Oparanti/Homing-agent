"""Command line: `homing <command>`. Parses arguments and calls homing.commands.

See docs/01-architecture.md#commands.
"""

from __future__ import annotations

import argparse
import os
import sys

from homing.commands import agent, cases, inputs, library
from homing.commands import demo as demo_command


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="homing", description="Gets a student ready for every class and test, from their class chats."
    )
    parser.add_argument("--home", dest="global_home", default=None,
                        help="Use this Homing folder instead of the one in .env (e.g. --home .homing-demo)")
    commands = parser.add_subparsers(dest="command", required=True)

    demo = commands.add_parser("demo", help="Run the made-up class end to end in its own folder (.homing-demo).")
    demo.add_argument("--mock", action="store_true", help="Use the recorded model answers: no key, no cost")
    demo.add_argument("--record", action="store_true", help="Record this run's model answers for --mock")
    demo.add_argument("--speed", type=float, default=0.0, help="Clock speed; 0 runs as fast as possible")
    demo.add_argument("--notify", choices=["console", "telegram"], default="console",
                      help="Where the student's messages go (telegram: your own bot and chat, from .env)")
    demo.add_argument("--class-dir", default="demo/class", help="The made-up class (default demo/class)")
    demo.add_argument("--demo-home", default=".homing-demo", help="The demo's own folder, emptied each run")

    stats = commands.add_parser(
        "stats", help="Count messages, documents and course codes in WhatsApp exports. Prints no names or text."
    )
    stats.add_argument("paths", nargs="+", help="Export .txt files, .zip files or folders")
    _add_date_order(stats)
    stats.add_argument("--mask-groups", action="store_true", help="Show groups as Group 1, Group 2 and so on")

    replay = commands.add_parser("replay", help="Feed exports through the pipeline in time order, on a fast clock.")
    replay.add_argument("paths", nargs="+", help="Export .txt files, .zip files or folders")
    replay.add_argument("--speed", type=float, default=0.0,
                        help="How many times faster than real time. 0 (the default) means as fast as possible.")
    replay.add_argument("--max-gap-hours", type=float, default=12.0,
                        help="Quiet gaps longer than this are skipped instead of waited out.")
    replay.add_argument("--sort-days", type=float, default=None,
                        help="Also sort, with the model, messages from the last N days, and check every label.")
    replay.add_argument("--notify", choices=["console", "telegram"], default=None,
                        help="Send alerts (and, with --speed above 0, briefs) to the terminal or to the student.")
    replay.add_argument("--linger-hours", type=float, default=0.0,
                        help="Keep the clock running this long after the last message, so later briefs go out.")
    replay.add_argument("--cases", action="store_true",
                        help="Open a case for each test or assignment the replay finds, and run it")
    replay.add_argument("--mock", action="store_true", help="Use only recorded model answers: no key, no cost")
    _add_date_order(replay)

    drop = commands.add_parser(
        "drop", help="Run every file in a folder (emails, pages, PDFs, notes, transcripts) through Homing."
    )
    drop.add_argument("folder")
    drop.add_argument("--home", default=None, help="Use a separate store, e.g. .homing-trap")

    commands.add_parser("run", help="Run live on Telegram until /stop or `homing stop`.")

    setup = commands.add_parser("setup", help="Work out the courses, official group, rep and timetable.")
    setup.add_argument("--timetable", nargs="+", default=[], help="Timetable screenshot(s)")
    setup.add_argument("--days", type=int, default=120, help="How far back to look")
    setup.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                       help="Correct a guess: reps=NAME,NAME, trusted=NAME,NAME, courses=CSC 505,CSC 515, official_channels=GROUP")
    setup.add_argument("--finish", action="store_true", help="Confirm and finish; Homing won't ask again")
    setup.add_argument("--mask", action="store_true", help="Mask names in the output")
    setup.add_argument("--people", action="store_true", help="Re-check who the class reps are (suggests, never overwrites)")

    deadlines = commands.add_parser("deadlines", help="List deadlines with their status and evidence.")
    deadlines.add_argument("--rebuild", action="store_true", help="Recompute every deadline from the checked labels")
    deadlines.add_argument("--evidence", action="store_true", help="Show each claim behind each deadline")
    deadlines.add_argument("--mask", action="store_true", help="Mask names and numbers in the output")

    library = commands.add_parser("library", help="File, read and take notes on study materials.")
    actions = library.add_subparsers(dest="action", required=True)
    add = actions.add_parser("add", help="File documents under their course, and read them.")
    add.add_argument("files", nargs="+")
    add.add_argument("--course", default="", help="The course code, if the file name doesn't say")
    add.add_argument("--notes", action="store_true", help="Also write checked notes on each new file (needs a model)")
    read = actions.add_parser("read", help="Read files filed before reading existed.")
    read.add_argument("--notes", action="store_true", help="Also write checked notes on every file without them")
    show = actions.add_parser("show", help="A file's notes: what it covers, by page.")
    show.add_argument("name", help="Part of the file's name, or its id")
    actions.add_parser("list", help="Show what's in the library, by course.")

    search = commands.add_parser("search", help="Search inside every file and message Homing holds.")
    search.add_argument("query", nargs="+")
    search.add_argument("--course", default="", help="Only files for this course")
    search.add_argument("--limit", type=int, default=8)
    search.add_argument("--in", dest="where", choices=["all", "files", "groups"], default="all")
    search.add_argument("--mask", action="store_true", help="Mask names and numbers in the output")

    case = commands.add_parser("case", help="Cases: the planner gets you ready for each test, exam or assignment.")
    case_actions = case.add_subparsers(dest="action", required=True)
    case_actions.add_parser("list", help="Every case, and the deadlines that will get one.")
    case_run = case_actions.add_parser("run", help="Run cases: plan, research, and write the study kit.")
    case_run.add_argument("ids", nargs="*", type=int, help="Case ids to run")
    case_run.add_argument("--deadline", type=int, action="append", default=[], help="Open and run the case for this deadline id")
    case_run.add_argument("--all", action="store_true", help="Open and run a case for every test or assignment due soon")
    case_run.add_argument("--mock", action="store_true", help="Use only recorded model answers: no key, no cost")
    case_run.add_argument("--notify", choices=["console", "telegram"], default="console")
    case_show = case_actions.add_parser("show", help="The case file: plan, every step and why, the notebook.")
    case_show.add_argument("id", type=int)
    case_show.add_argument("--kit", action="store_true", help="Also print the study kit")
    case_show.add_argument("--mask", action="store_true", help="Mask names, for showing it on screen")

    watch = commands.add_parser("watch", help="The live view: follow a run's trace as it happens.")
    watch.add_argument("trace", nargs="?", default=None, help="A trace file; the newest run by default")
    watch.add_argument("--all", action="store_true", help="Also show every message as it arrives")
    watch.add_argument("--once", action="store_true", help="Print what's there and stop, without following")

    ask = commands.add_parser("ask", help="Ask Homing, as on Telegram: 'where is CSC 505 tomorrow?'")
    ask.add_argument("question", nargs="+")
    ask.add_argument("--mock", action="store_true", help="Use only recorded answers: no key, no cost")

    stop = commands.add_parser("stop", help="The kill switch: stop any running agent now.")
    stop.add_argument("--clear", action="store_true", help="Turn the kill switch off so runs can start again.")
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    args = build_parser().parse_args(argv)
    if args.global_home:
        os.environ["HOMING_HOME"] = args.global_home  # load_settings: the environment wins over .env
    day_first = _day_first(args) if hasattr(args, "day_first") else None

    if args.command == "demo":
        return demo_command.demo(class_dir=args.class_dir, home=args.demo_home, mock=args.mock, record=args.record,
                                 speed=args.speed, notify=args.notify)
    if args.command == "stats":
        return inputs.stats(args.paths, day_first=day_first, mask_groups=args.mask_groups)
    if args.command == "replay":
        return inputs.replay(
            args.paths,
            speed=args.speed,
            max_gap_hours=args.max_gap_hours,
            day_first=day_first,
            sort_days=args.sort_days,
            notify=args.notify,
            linger_hours=args.linger_hours,
            cases=args.cases,
            mock=args.mock,
        )
    if args.command == "drop":
        return inputs.drop(args.folder, home=args.home)
    if args.command == "run":
        return agent.run()
    if args.command == "setup":
        return agent.setup(args.timetable, days=args.days, sets=args.set, finish_now=args.finish, mask=args.mask,
                           people=args.people)
    if args.command == "deadlines":
        return agent.deadlines(rebuild=args.rebuild, evidence=args.evidence, mask=args.mask)
    if args.command == "library":
        if args.action == "add":
            return library.add(args.files, course=args.course, notes=args.notes)
        if args.action == "read":
            return library.read(notes=args.notes)
        if args.action == "show":
            return library.show(args.name)
        return library.list_()
    if args.command == "search":
        return library.search(" ".join(args.query), course=args.course, limit=args.limit, mask=args.mask, where=args.where)
    if args.command == "case":
        if args.action == "run":
            return cases.run(args.ids, deadline_ids=args.deadline, all_due=args.all, mock=args.mock, notify=args.notify)
        if args.action == "show":
            return cases.show(args.id, kit=args.kit, mask=args.mask)
        return cases.list_()
    if args.command == "watch":
        return agent.watch(args.trace, show_all=args.all, once=args.once)
    if args.command == "stop":
        return agent.stop(clear=args.clear)
    if args.command == "ask":
        from homing.commands.ask import ask as ask_command

        return ask_command(" ".join(args.question), mock=args.mock)
    return 2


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
