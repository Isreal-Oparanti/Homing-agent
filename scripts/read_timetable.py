"""Can the models read a timetable screenshot? Sends the images to each model and prints the classes.

    uv run python scripts/read_timetable.py IMAGE [IMAGE ...]
"""

from __future__ import annotations

import asyncio
import base64
import mimetypes
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from homing.config import load_settings  # noqa: E402
from homing.llm.gateway import Gateway  # noqa: E402
from homing.llm.schemas import TIMETABLE_SCHEMA  # noqa: E402
from homing.store.repo import Store  # noqa: E402

PROMPT = (
    "These screenshots show one student's weekly class timetable, possibly scrolled across "
    "several images that overlap. List every class once: day (Monday to Sunday), start and end "
    "in 24-hour HH:MM, the course code exactly as written, and the venue exactly as written. "
    "Don't list a class twice because it appears in two screenshots."
)


async def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    images = [Path(p) for p in sys.argv[1:]]
    settings = load_settings(Path(".env"))
    content: list[dict] = [{"type": "text", "text": PROMPT}]
    for image in images:
        mime = mimetypes.guess_type(image.name)[0] or "image/png"
        data = base64.b64encode(image.read_bytes()).decode()
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{data}"}})

    store = Store.open(settings.db_path)
    gateway = Gateway(
        base_url=settings.model_base_url,
        api_key=settings.model_api_key,
        store=store,
        trace=None,
        run_id="timetable-check",
        token_budget=settings.token_budget,
    )
    try:
        for model in (settings.model_sort, settings.model_judge):
            started = time.perf_counter()
            answer = await gateway.complete(
                purpose="timetable",
                model=model,
                messages=[{"role": "user", "content": content}],
                schema=TIMETABLE_SCHEMA,
                schema_name="timetable",
            )
            print(f"=== {model}: {time.perf_counter() - started:.1f} s, {answer.prompt_tokens + answer.completion_tokens:,} tokens")
            for c in answer.data["classes"]:
                print(f"  {c['day']:<10} {c['start']}-{c['end']}  {c['course']:<8} at {c['venue']}")
    finally:
        await gateway.aclose()
        store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
