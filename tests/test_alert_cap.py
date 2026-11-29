"""The daily alert cap is a runaway guard, and it's never silent (Isreal's live test, 29 Nov: a cap
of 5 held back "New" and "Confirmed" without a word)."""

import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo

from homing.clock import FastClock
from homing.store.repo import Store
from homing.tools.notify import ALERT_CAP, ConsoleNotifier

LAGOS = ZoneInfo("Africa/Lagos")


def test_the_cap_is_high_and_reaching_it_says_so_once(tmp_path):
    assert ALERT_CAP >= 30
    store = Store.open(tmp_path / "homing.db")
    shown = []
    notifier = ConsoleNotifier(store, None, FastClock(datetime(2026, 11, 29, 17, 0, tzinfo=LAGOS)), LAGOS,
                               alert_cap=2, out=shown.append)

    async def go():
        return [await notifier.send(f"alert {n}", kind="alert") for n in range(4)]

    assert asyncio.run(go()) == [True, True, False, False]
    notices = [s for s in shown if "📵 That's 2 alerts today" in s]
    assert len(notices) == 1 and "still show in your briefs" in notices[0]
