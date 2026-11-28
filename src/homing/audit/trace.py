"""The trace: one JSON line for every step a run takes. See docs/02-data-model.md#trace-events.

If it isn't in the trace, it didn't happen. The live view and the judges both read this file.
"""

from __future__ import annotations

import json
import secrets
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from homing.clock import Clock
from homing.privacy import redact_secrets
from homing.store.repo import iso


def new_run_id() -> str:
    return f"r_{datetime.now(UTC):%Y%m%dT%H%M%SZ}_{secrets.token_hex(2)}"


class Trace:
    """Appends events to traces/<run-id>.jsonl, flushing after each one.

    t is the agent's clock (simulated in a replay); wall is the real time it was written.
    """

    def __init__(self, path: Path, run_id: str, clock: Clock) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.run_id = run_id
        self._clock = clock
        self._file = path.open("a", encoding="utf-8")
        self._seq = 0

    def emit(self, type_: str, summary: str = "", **detail: Any) -> dict[str, Any]:
        self._seq += 1
        event = {
            "t": iso(self._clock.now()),
            "wall": iso(datetime.now(UTC)),
            "run": self.run_id,
            "seq": self._seq,
            "type": type_,
            "summary": summary,
            "detail": detail,
        }
        # Defence in depth: nothing shaped like a key or token is ever written to a trace,
        # whatever an error message or a message happened to contain.
        self._file.write(redact_secrets(json.dumps(event, ensure_ascii=False, default=str)) + "\n")
        self._file.flush()
        return event

    def close(self) -> None:
        if not self._file.closed:
            self._file.close()


def read_trace(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]
