"""Replay: feed past messages through the live pipeline, in time order, on a fast clock.

The same code path as a live run, so a replay of last semester tests what the live
agent would have done. Long quiet gaps are skipped, so idle weeks don't take real time.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from datetime import timedelta, tzinfo
from pathlib import Path

from homing.clock import FastClock
from homing.records import Message
from homing.sources.whatsapp import read_export


def load_messages(
    paths: Iterable[str | Path], *, tz: tzinfo, day_first: bool | None = None
) -> list[Message]:
    """Every message from every export, merged into one timeline."""
    messages: list[Message] = []
    for path in paths:
        messages.extend(read_export(path, tz=tz, day_first=day_first))
    messages.sort(key=lambda message: (message.sent_at, message.channel))
    return messages


async def feed(
    messages: list[Message],
    queue: asyncio.Queue[Message | None],
    clock: FastClock,
    *,
    max_gap: timedelta = timedelta(hours=12),
    linger: timedelta = timedelta(0),
) -> None:
    """Put each message on the queue at its time, then None to say the replay is over.

    linger keeps the clock running after the last message, so briefs due after it still go out.
    """
    for message in messages:
        if message.sent_at - clock.now() > max_gap:
            clock.jump_to(message.sent_at - timedelta(minutes=1))
        await clock.sleep_until(message.sent_at)
        await queue.put(message)
    if linger and messages:
        await clock.sleep_until(messages[-1].sent_at + linger)
    await queue.put(None)
