"""`homing ask "where is CSC 505 tomorrow?"`: ask Homing from the terminal, as the student does on Telegram.

After `homing demo --mock`, `homing --home .homing-demo ask "…"` answers the demo's own questions with no
key, from the recording. With MODEL_API_KEY set, any question works.
"""

from __future__ import annotations

import asyncio
import sys
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from homing.agent.ask import answer
from homing.agent.messages import to_plain
from homing.config import load_settings
from homing.llm.gateway import CacheMiss, Gateway
from homing.store.repo import Store


def ask(question: str, *, mock: bool) -> int:
    settings = load_settings()
    if not settings.db_path.exists():
        print(f"Nothing to ask about yet: no Homing store at {settings.db_path}. Run the demo first:"
              " uv run homing demo --mock", file=sys.stderr)
        return 1
    tz = ZoneInfo(settings.timezone)
    store = Store.open(settings.db_path)
    try:
        saved = store.get_profile("clock_now")  # the demo's own "now", so "tomorrow" means what it meant there
        now = datetime.fromisoformat(saved) if saved else datetime.now(UTC)
        offline = mock or not settings.model_api_key

        async def go() -> str:
            gateway = Gateway(base_url=settings.model_base_url, api_key=settings.model_api_key, store=store,
                              trace=None, run_id="ask", token_budget=settings.token_budget, mock=offline)
            try:
                return await answer(store, gateway, settings.model_judge, question, now, tz)
            finally:
                await gateway.aclose()

        try:
            print(to_plain(asyncio.run(go())))
        except CacheMiss:
            print("That question wasn't recorded for the demo, and there's no MODEL_API_KEY to ask the model.\n"
                  "Try one of the demo's questions (demo/class/asks.json), or set MODEL_API_KEY in .env.")
            return 1
        return 0
    finally:
        store.close()
