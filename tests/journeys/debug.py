"""Run one journey and print why it ended the way it did: uv run python -m tests.journeys.debug C1"""

import asyncio
import sys
import tempfile
from pathlib import Path

from tests.journeys.harness import run_journey
from tests.journeys.journeys import JOURNEYS


async def main(key: str) -> None:
    journey = next(j for j in JOURNEYS if j.id == key)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        result = await run_journey(journey, Path(tmp) / ".homing")
        print("status:", result.status, "| error:", result.error)
        for event in result.trace:
            if event["type"] in ("run_failed", "file_failed", "tool_error", "tool_result", "guard_blocked",
                                 "delivery_failed", "sort_failed"):
                print(f"  {event['type']}: {event['summary'][:300]}")
        failed = [e for e in result.trace if e["type"] == "run_failed"]
        if failed:
            print("detail:", failed[-1].get("detail"))


asyncio.run(main(sys.argv[1]))
