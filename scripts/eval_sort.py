"""Eval E1: sort real messages with two models and make a grading sheet. See docs/08-testing-evals.md.

Sampling: 10 windows of 20 consecutive messages, the way the live agent sees them.
7 windows are centred on messages with deadline, change or notes words (otherwise a
random sample would hold almost no deadlines, since about 1 in 115 messages is one);
3 windows are random. All from the last 12 months, spread across the groups.

The sheet holds masked messages only (Person 01, [number 1]) and is written to
.homing/evals/, which git ignores. Run:
    .venv\\Scripts\\python.exe -I scripts/eval_sort.py
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import random
import re
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from homing.agent.sort import sort_batch  # noqa: E402
from homing.audit.trace import Trace, new_run_id  # noqa: E402
from homing.clock import RealClock  # noqa: E402
from homing.config import load_settings  # noqa: E402
from homing.llm.gateway import Gateway  # noqa: E402
from homing.privacy import Masker  # noqa: E402
from homing.records import Message  # noqa: E402
from homing.store.repo import Store  # noqa: E402

DEADLINE = re.compile(r"\b(assignments?|submit\w*|submission|deadline|due|tests?|exams?|quiz\w*|c\.?a\b|projects?|presentations?|practicals?|reports?|seminars?)\b", re.I)
CHANGE = re.compile(r"\b(postpone\w*|moved|shifted|reschedul\w*|cancel\w*|no longer|instead|venue|changed|not holding|no class|no lecture|holding)\b", re.I)
MATERIAL = re.compile(r"\b(notes?|slides?|pdf|handouts?|past questions?|pq|materials?|textbooks?)\b", re.I)


def interesting(message: Message) -> bool:
    text = message.text
    return bool(DEADLINE.search(text) or CHANGE.search(text) or MATERIAL.search(text))


def pick_windows(store: Store, *, windows: int, size: int, seed: int) -> list[list[Message]]:
    rng = random.Random(seed)
    since = datetime.now(UTC) - timedelta(days=365)
    by_channel = {}
    for channel in store.channels():
        usable = [m for m in store.messages(channel) if not m.is_system and not m.is_deleted and m.sent_at >= since]
        if len(usable) >= size:
            by_channel[channel] = usable
    channels = sorted(by_channel, key=lambda c: -len(by_channel[c]))
    chosen: list[tuple[str, int]] = []

    def free(channel: str, start: int) -> bool:
        return all(c != channel or abs(s - start) >= size for c, s in chosen)

    targeted = round(windows * 0.7)
    for i in range(windows):
        channel = channels[i % len(channels)]
        pool = by_channel[channel]
        for _ in range(200):
            if i < targeted:
                centres = [j for j, m in enumerate(pool) if interesting(m)]
                centre = rng.choice(centres) if centres else rng.randrange(len(pool))
                start = max(0, min(centre - size // 2, len(pool) - size))
            else:
                start = rng.randrange(0, len(pool) - size + 1)
            if free(channel, start):
                chosen.append((channel, start))
                break
    return [by_channel[c][s : s + size] for c, s in chosen]


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--windows", type=int, default=10)
    parser.add_argument("--size", type=int, default=20)
    parser.add_argument("--seed", type=int, default=28)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    settings = load_settings(Path(".env"))
    tz = ZoneInfo(settings.timezone)
    store = Store.open(settings.db_path)
    batches = pick_windows(store, windows=args.windows, size=args.size, seed=args.seed)
    models = {"ember": settings.model_sort, "spark": settings.model_judge}

    run_id = new_run_id()
    trace = Trace(settings.traces_dir / f"{run_id}.jsonl", run_id, RealClock())
    gateway = Gateway(
        base_url=settings.model_base_url,
        api_key=settings.model_api_key,
        store=store,
        trace=trace,
        run_id=run_id,
        token_budget=settings.token_budget,
    )
    masker = Masker()
    group_label = {c: f"Group {i}" for i, c in enumerate(store.channels(), start=1)}
    results: dict[str, dict[str, object]] = {}
    summary: dict[str, dict[str, float]] = {name: {"seconds": 0, "prompt": 0, "completion": 0, "reasoning": 0, "missing": 0, "quotes_found": 0, "quotes_given": 0} for name in models}

    try:
        for name, model in models.items():
            for index, batch in enumerate(batches, start=1):
                started = time.perf_counter()
                sortings, answer = await sort_batch(gateway, batch, model=model, tz=tz, masker=masker, purpose="eval_sort")
                s = summary[name]
                s["seconds"] += time.perf_counter() - started
                s["prompt"] += answer.prompt_tokens
                s["completion"] += answer.completion_tokens
                s["reasoning"] += answer.reasoning_tokens
                for message, sorting in zip(batch, sortings):
                    results.setdefault(message.id, {})[name] = sorting
                    s["missing"] += sorting.missing
                    if sorting.quote:
                        s["quotes_given"] += 1
                        s["quotes_found"] += sorting.quote in message.text
                print(f"{name} window {index}/{len(batches)} done")
    finally:
        await gateway.aclose()
        trace.close()

    out_dir = settings.home / "evals"
    out_dir.mkdir(parents=True, exist_ok=True)
    sheet = out_dir / f"sort-eval-{run_id}.csv"
    columns = ["row", "window", "group", "time", "from", "message", "ember_kind", "spark_kind", "RIGHT_KIND", "notes", "ember_course", "spark_course", "ember_due", "spark_due", "ember_quote", "spark_quote", "message_id"]
    with sheet.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        row = 0
        for window, batch in enumerate(batches, start=1):
            for message in batch:
                row += 1
                e, p = results[message.id]["ember"], results[message.id]["spark"]
                lines = [message.text] + [f"[{a.kind}: {a.display_name or 'left out'}]" for a in message.attachments]
                agreed = e.kind if e.kind == p.kind and not e.missing else ""
                writer.writerow({
                    "row": row,
                    "window": window,
                    "group": group_label.get(message.channel, "?"),
                    "time": message.sent_at.astimezone(tz).strftime("%Y-%m-%d %a %H:%M"),
                    "from": masker.add_name(message.sender) or "system",
                    "message": masker.mask(" / ".join(line for line in lines if line)),
                    "ember_kind": e.kind or "(skipped)",
                    "spark_kind": p.kind or "(skipped)",
                    "RIGHT_KIND": agreed,
                    "notes": "",
                    "ember_course": e.course,
                    "spark_course": p.course,
                    "ember_due": masker.mask(e.due_text),
                    "spark_due": masker.mask(p.due_text),
                    "ember_quote": masker.mask(e.quote),
                    "spark_quote": masker.mask(p.quote),
                    "message_id": message.id,
                })
    (out_dir / f"sort-eval-{run_id}.summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    total = sum(len(b) for b in batches)
    agree = sum(1 for r in results.values() if r["ember"].kind == r["spark"].kind)
    print(f"\n{total} messages in {len(batches)} windows; the models agree on {agree}")
    for name, s in summary.items():
        print(
            f"  {name}: {s['seconds']:.0f} s, tokens in {s['prompt']:,} out {s['completion']:,} "
            f"(reasoning {s['reasoning']:,}), skipped {s['missing']}, quotes found {s['quotes_found']}/{s['quotes_given']}"
        )
    print(f"Sheet: {sheet}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
