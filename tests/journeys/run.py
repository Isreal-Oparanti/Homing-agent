"""Run every student journey and write the scorecard.

    uv run python -m tests.journeys.run            # all journeys
    uv run python -m tests.journeys.run A1 C4      # only these

The scorecard goes to tests/journeys/SCORECARD.md. See docs/11-student-journeys.md.
"""

from __future__ import annotations

import asyncio
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

from tests.journeys.harness import LAGOS, basics, run_journey
from tests.journeys.journeys import JOURNEYS, SPECIAL

SCORECARD = Path(__file__).with_name("SCORECARD.md")


async def main(only: list[str]) -> int:
    rows = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        for journey in JOURNEYS:
            if only and journey.id not in only:
                continue
            began = time.monotonic()
            result = await run_journey(journey, Path(tmp) / journey.id / ".homing")
            problems = basics(result) + (journey.check(result) if not result.error else [])
            rows.append((journey.id, journey.title, journey.priority, problems, time.monotonic() - began, result.sent))
            print(f"{journey.id:4} {'PASS' if not problems else 'FAIL'}  {journey.title}", flush=True)
            for problem in problems:
                print(f"       - {problem}", flush=True)
        for key, (title, priority, runner) in SPECIAL.items():
            if only and key not in only:
                continue
            began = time.monotonic()
            problems = await runner(Path(tmp) / key / ".homing")
            rows.append((key, title, priority, problems, time.monotonic() - began, []))
            print(f"{key:4} {'PASS' if not problems else 'FAIL'}  {title}", flush=True)
            for problem in problems:
                print(f"       - {problem}", flush=True)

    rows.sort(key=lambda row: (row[0][0], int(row[0][1:])))
    passed = sum(1 for row in rows if not row[3])
    must = [row for row in rows if row[2] == "Must"]
    must_passed = sum(1 for row in must if not row[3])
    lines = [
        "# Journey scorecard",
        "",
        f"Run {datetime.now(LAGOS):%a %d %b %Y, %H:%M} (Lagos), through the real live path with Telegram and the model "
        "faked at the network edge. The journeys and their expected results are in "
        "[docs/11-student-journeys.md](../../docs/11-student-journeys.md), written before this ran.",
        "",
        f"**{passed} of {len(rows)} pass. Must: {must_passed} of {len(must)}.**",
        "",
        "| # | Journey | Priority | Result | What went wrong |",
        "|---|---|---|---|---|",
    ]
    for key, title, priority, problems, _, _ in rows:
        what = "; ".join(problems).replace("|", "\\|") if problems else ""
        lines.append(f"| {key} | {title} | {priority} | {'✅ pass' if not problems else '❌ fail'} | {what} |")
    lines += ["", "## What the student received in each journey", ""]
    for key, title, _, _, _, sent in rows:
        if not sent:
            continue
        lines += [f"**{key}. {title}**", "", "```"]
        for text in sent:
            lines += [text, "---"]
        lines += ["```", ""]
    SCORECARD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{passed} of {len(rows)} pass (Must: {must_passed} of {len(must)}). Scorecard: {SCORECARD}")
    return 0 if must_passed == len(must) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
