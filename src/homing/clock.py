"""Clocks. The real one for live runs; a fast one for replays and the demo.

Every part of Homing asks the clock for the time instead of calling datetime.now(),
so a replay of last semester can run in minutes and briefs still fire in order.
"""

from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime, timedelta
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime: ...

    async def sleep_until(self, when: datetime) -> None: ...


class RealClock:
    def now(self) -> datetime:
        return datetime.now(UTC)

    async def sleep_until(self, when: datetime) -> None:
        delay = (when - self.now()).total_seconds()
        if delay > 0:
            await asyncio.sleep(delay)


class FastClock:
    """Simulated time that starts at `start` and runs `speed` times faster than real time.

    speed=0 means time only moves when something jumps it forward: a replay then runs
    as fast as the machine allows.
    """

    def __init__(self, start: datetime, speed: float = 0.0) -> None:
        if start.tzinfo is None:
            raise ValueError("FastClock needs an aware start time")
        self._start = start
        self._speed = max(speed, 0.0)
        self._t0 = time.monotonic()
        self._offset = timedelta(0)

    @property
    def speed(self) -> float:
        return self._speed

    def now(self) -> datetime:
        elapsed = time.monotonic() - self._t0
        return self._start + self._offset + timedelta(seconds=elapsed * self._speed)

    def jump_to(self, when: datetime) -> None:
        current = self.now()
        if when > current:
            self._offset += when - current

    async def sleep_until(self, when: datetime) -> None:
        if self._speed == 0:
            self.jump_to(when)
            await asyncio.sleep(0)
            return
        # Short real sleeps, so a jump made elsewhere is noticed quickly.
        while (remaining := (when - self.now()).total_seconds()) > 0:
            await asyncio.sleep(min(remaining / self._speed, 0.25))
