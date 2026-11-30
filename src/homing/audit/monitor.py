"""The live view: `homing watch` follows a run's trace and shows what the agent is doing and why.

It reads the same trace file the judges read, so it can never show something the trace
doesn't record. Each step is one line; a running tally shows messages, labels, decisions,
deliveries, refusals and the tokens used so far.
"""

from __future__ import annotations

import json
import time
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Event types worth a line of their own. message_seen is counted, not shown (a replay
# can see thousands), unless show_all is on.
_SHOWN = {
    "run_started", "run_finished", "run_stopped", "run_failed",
    "screen_flag", "sorting", "sort_failed", "decision", "tool_call", "tool_result",
    "guard_blocked", "delivery", "delivery_failed", "brief_skipped", "student_command",
    "claim_unmatched", "file_failed", "source_error", "setup", "model_call",
    "tool_error", "case_opened", "case_started", "case_plan", "case_step", "case_ready", "case_blocked",
    "case_stopped", "class_update", "rerouted", "new_work", "student_question", "ask",
}
_LABEL = {
    "run_started": "START", "run_finished": "DONE", "run_stopped": "STOPPED", "run_failed": "FAILED",
    "screen_flag": "FLAG", "sorting": "LABEL", "sort_failed": "RETRY", "decision": "DECIDE",
    "tool_call": "TOOL", "tool_result": "RESULT", "guard_blocked": "BLOCKED", "delivery": "SENT",
    "delivery_failed": "NOT SENT", "brief_skipped": "SKIPPED", "student_command": "COMMAND",
    "claim_unmatched": "UNMATCHED", "file_failed": "FILE ERR", "source_error": "SOURCE ERR",
    "setup": "SETUP", "model_call": "MODEL", "message_seen": "MESSAGE",
    "tool_error": "REFUSED", "case_opened": "CASE", "case_started": "CASE", "case_plan": "PLAN",
    "case_step": "THINK", "case_ready": "READY", "case_blocked": "STUCK", "case_stopped": "STOPPED",
    "class_update": "CLASS", "rerouted": "REROUTED", "new_work": "NEW INFO", "student_question": "QUESTION",
    "ask": "ANSWER",
}
ENDS = {"run_finished", "run_stopped", "run_failed"}


@dataclass
class Tally:
    run: str = ""
    status: str = "running"
    messages: int = 0
    labels: Counter[str] = field(default_factory=Counter)
    dropped: int = 0
    flagged: int = 0
    decisions: int = 0
    tool_calls: int = 0
    sent: int = 0
    not_sent: int = 0
    blocked: int = 0
    model_calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    model_ms: int = 0
    last: str = ""

    def add(self, event: dict[str, Any]) -> None:
        kind, detail = event.get("type", ""), event.get("detail", {}) or {}
        self.run = event.get("run", self.run)
        if kind == "message_seen":
            self.messages += 1
        elif kind == "sorting":
            if detail.get("verified"):
                self.labels[detail.get("kind") or "?"] += 1
            else:
                self.dropped += 1
        elif kind == "screen_flag":
            self.flagged += 1
        elif kind == "decision":
            self.decisions += 1
        elif kind == "tool_call":
            self.tool_calls += 1
        elif kind == "tool_error":
            self.blocked += 1
        elif kind == "delivery":
            self.sent += 1
        elif kind == "delivery_failed":
            self.not_sent += 1
        elif kind == "guard_blocked":
            self.blocked += 1
        elif kind == "model_call":
            self.model_calls += 1
            self.tokens_in += int(detail.get("prompt_tokens") or 0)
            self.tokens_out += int(detail.get("completion_tokens") or 0)
            self.model_ms += int(detail.get("ms") or 0)
        if kind in ENDS:
            self.status = kind.removeprefix("run_")
        if kind != "message_seen":
            self.last = event.get("summary", "")

    def line(self) -> str:
        labels = ", ".join(f"{k} {n}" for k, n in self.labels.most_common()) or "none"
        return (
            f"[{self.status}] messages {self.messages:,} | labels: {labels} | dropped {self.dropped} | "
            f"flagged {self.flagged} | decisions {self.decisions} | tool calls {self.tool_calls} | "
            f"sent {self.sent}" + (f" (failed {self.not_sent})" if self.not_sent else "") + " | "
            f"blocked {self.blocked} | model calls {self.model_calls}, tokens {self.tokens_in + self.tokens_out:,} "
            f"({self.tokens_in:,} in, {self.tokens_out:,} out), {self.model_ms / 1000:.0f} s"
        )


def format_event(event: dict[str, Any], *, show_all: bool = False) -> str | None:
    """One readable line for an event, or None if it's only counted."""
    kind = event.get("type", "")
    if kind not in _SHOWN and not (show_all and kind == "message_seen"):
        return None
    detail = event.get("detail", {}) or {}
    when = (event.get("t") or "")[11:19]
    text = f"{when}  {_LABEL.get(kind, kind.upper()):<10} {event.get('summary', '')}"
    reason = detail.get("reason")
    if kind == "decision" and reason:
        text += f"\n{'':20}why: {reason}"
    if kind in ("tool_call", "tool_result", "tool_error", "guard_blocked") and detail.get("tool"):
        text += f"  [{detail['tool']}]"
    if kind == "case_plan" and detail.get("plan"):
        text = f"{when}  {'PLAN':<10} the plan, as the planner has it now:"
        text += "".join(f"\n{'':20}{i}. {step}" for i, step in enumerate(detail["plan"], 1))
    if kind == "case_step" and detail.get("step"):
        text = f"{when}  {'THINK':<10} step {detail['step']}: {event.get('summary', '')}"
    return text


def read_new_lines(path: Path, offset: int) -> tuple[list[dict[str, Any]], int]:
    """Complete JSON lines written since offset, and the new offset. A half-written line waits."""
    with path.open("rb") as handle:
        handle.seek(offset)
        data = handle.read()
    events, consumed = [], 0
    for raw in data.split(b"\n")[:-1]:  # the last piece has no newline yet
        consumed += len(raw) + 1
        if raw.strip():
            try:
                events.append(json.loads(raw.decode("utf-8")))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
    return events, offset + consumed


def latest_trace(traces_dir: Path) -> Path | None:
    traces = sorted(traces_dir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    return traces[-1] if traces else None


def watch(
    path: Path,
    *,
    follow: bool = True,
    show_all: bool = False,
    poll_s: float = 0.25,
    tally_every_s: float = 5.0,
    out: Callable[[str], None] = print,
    stop_after_s: float | None = None,
) -> Tally:
    """Print each step of a run as it happens, with a running tally. Returns at the run's end."""
    tally, offset = Tally(), 0
    started = last_tally = time.monotonic()
    out(f"Watching {path}")
    while True:
        events, offset = read_new_lines(path, offset)
        for event in events:
            tally.add(event)
            line = format_event(event, show_all=show_all)
            if line:
                out(line)
        now = time.monotonic()
        if tally.status != "running" or not follow:
            out(tally.line())
            return tally
        if now - last_tally >= tally_every_s:
            out(tally.line())
            last_tally = now
        if stop_after_s is not None and now - started >= stop_after_s:
            out(tally.line())
            return tally
        time.sleep(poll_s)


def iter_trace(path: Path) -> Iterator[dict[str, Any]]:
    events, _ = read_new_lines(path, 0)
    yield from events
