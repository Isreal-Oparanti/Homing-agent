"""Check the REAL model on the work check: does it tell the assignment question apart from talk about it?

    uv run python -m tests.journeys.model_check

The journey harness fakes the model, so it proves the plumbing, not the judgment. This runs the real
model (MODEL_API_KEY in .env) on made-up messages, no classmate's words, and prints a scorecard.
"""

import asyncio
import tempfile
from pathlib import Path

from homing.agent.new_info import judge
from homing.config import load_settings
from homing.llm.gateway import Gateway
from homing.store.repo import Store

DEADLINE = {"course": "CSC 515", "item": "assignment 3"}
EXAMPLES = [  # (message, is it the work itself?)
    ("Assignment: Discuss the causes of deadlock", True),
    ("Here's the question for the assignment: explain round robin scheduling", True),
    ("This is the CSC 515 assignment o 👇 read chapter 4 and summarise it", True),
    ("Q1. Define deadlock. Q2. State the four Coffman conditions", True),
    ("CSC 515 Assignment 3: write two pages on deadlock prevention, with examples", True),
    ("Dr Ade said we should answer questions 2 and 5 from the textbook, CSC 515 assignment", True),
    ("CSC 515 assignment, somebody explain it to me abeg", False),
    ("This assignment is too hard o, I never start", False),
    ("The assignment is due Friday by 10am", False),
    ("Has anyone started the deadlock assignment", False),
    ("lol who else is tired today", False),
    ("I submitted mine already, the questions were not too bad", False),
]


async def main() -> int:
    settings = load_settings()
    if not settings.model_api_key:
        print("Set MODEL_API_KEY in .env first.")
        return 1
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        store = Store.open(Path(tmp) / "homing.db")
        gateway = Gateway(base_url=settings.model_base_url, api_key=settings.model_api_key, store=store, trace=None,
                          run_id="model-check", token_budget=200_000)
        right = 0
        print(f"model: {settings.model_sort}\n")
        for text, expected in EXAMPLES:
            words = await judge(gateway, settings.model_sort, None, DEADLINE, text, "Femi Bello")
            got = bool(words)
            right += got == expected
            print(f"{'ok  ' if got == expected else 'WRONG'} expected {'the work' if expected else 'not it':8} "
                  f"got {'the work' if got else 'not it':8} {text[:60]!r}" + (f" -> {words[:50]!r}" if words else ""),
                  flush=True)
        await gateway.aclose()
        store.close()
    print(f"\n{right} of {len(EXAMPLES)} right")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
