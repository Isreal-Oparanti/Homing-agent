"""The case desk: which deadlines get a case, and when a case runs (again).

A test, exam or assignment for a known course, due within OPEN_WITHIN (or undated but
mentioned recently), gets a case. A finished case runs again when its deadline changes, and
closes when the deadline is cancelled or past. Live runs work through the queue in the
background; replays run each case at once, so every replay takes the same steps.
See docs/steps/16-cases.md.
"""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime, timedelta

from homing.agent import messages
from homing.agent.deadlines import Change
from homing.audit.trace import Trace
from homing.clock import Clock
from homing.llm.gateway import BudgetExceeded
from homing.store.repo import Store


OPEN_WITHIN = timedelta(days=21)


STUDY_WORK = {
    "test", "exam", "quiz", "assignment", "project", "presentation", "practical", "lab report",
    "practical report", "term paper", "essay", "seminar", "tutorial", "defence", "report",
}


def wants_case(deadline, now: datetime, last_claim_at: str | None = None) -> bool:
    """Tests, exams and assignments for a known course, not cancelled or past, due within OPEN_WITHIN.

    An undated one gets a case only if someone mentioned it within OPEN_WITHIN: an exam
    named once in September, with no course and no date, is nothing to prepare for now.
    """
    work = re.sub(r"\s+\d+$", "", deadline["item"])
    if work not in STUDY_WORK or deadline["status"] in ("cancelled", "past") or deadline["course"] == "General":
        return False
    if not deadline["planning_due_at"]:
        if last_claim_at is None:
            return False
        mentioned = datetime.fromisoformat(last_claim_at.replace("Z", "+00:00"))
        return now - mentioned <= OPEN_WITHIN
    due = datetime.fromisoformat(deadline["planning_due_at"].replace("Z", "+00:00"))
    return now < due <= now + OPEN_WITHIN


def _last_claim_at(store: Store, deadline_id: int) -> str | None:
    claims = store.claims_for(deadline_id)
    return claims[-1]["sent_at"] if claims else None


def goal_for(deadline) -> str:
    name = messages.title(deadline["course"], deadline["item"])
    if re.sub(r"\s+\d+$", "", deadline["item"]) in ("test", "exam", "quiz"):
        return f"the student walks into the {name} prepared"
    return f"the student has what they need to finish the {name} on time"


class CaseDesk:
    """Opens a case when a deadline needs one, runs it again when its deadline changes, one at a time."""

    def __init__(self, store: Store, runner: CaseRunner, clock: Clock, trace: Trace | None) -> None:
        self.store = store
        self.runner = runner
        self.clock = clock
        self.trace = trace
        self.queue: asyncio.Queue[int] = asyncio.Queue()
        self._queued: set[int] = set()
        self._running: int | None = None
        self._pending: dict[int, list[tuple[int, dict, str]]] = {}  # new information for the case that's running

    def _enqueue(self, case_id: int) -> None:
        if case_id not in self._queued:
            self._queued.add(case_id)
            self.queue.put_nowait(case_id)

    def open_for(self, deadline) -> int:
        case_id = self.store.open_case(deadline["id"], goal_for(deadline), self.clock.now())
        if self.trace is not None:
            self.trace.emit("case_opened", f"case {case_id} opened for "
                            f"{messages.title(deadline['course'], deadline['item'])}", case_id=case_id,
                            deadline_id=deadline["id"])
        return case_id

    def notice(self, change: Change) -> None:
        """A deadline changed: open its case, or run the case again if it has finished before."""
        deadline = self.store.deadline(change.deadline_id)
        case = self.store.case_for_deadline(change.deadline_id)
        if case is None:
            if wants_case(deadline, self.clock.now(), _last_claim_at(self.store, deadline["id"])):
                self._enqueue(self.open_for(deadline))
            return
        if deadline["status"] in ("cancelled", "past"):
            # Nothing left to get ready for: no re-run, no tokens spent. The alert already told the student.
            if case["status"] != "closed":
                self.store.update_case(case["id"], self.clock.now(), status="closed",
                                       reason=f"the deadline is {deadline['status']}")
            return
        if change.confirmed or change.rumour:
            return  # the same date as before: the kit already fits it, so no re-run and no tokens
        if case["status"] in ("ready", "blocked", "failed", "stopped"):
            why = f"the deadline changed (now {change.decision.status})"
            self.store.update_case(case["id"], self.clock.now(), status="stale", reason=why)
            self._enqueue(case["id"])

    def add_work(self, deadline_id: int, note: dict | None, why: str) -> bool:
        """New information for this deadline (the assignment question, a brief): code puts its words in the
        kit's notebook, so the kit has them whatever the planner does, and the case runs again to build on them.
        True if the kit will have it; False if there's no kit to add it to, or nothing readable (a photo)."""
        if note is None:
            return False
        deadline = self.store.deadline(deadline_id)
        case = self.store.case_for_deadline(deadline_id)
        if case is None:
            if not wants_case(deadline, self.clock.now(), _last_claim_at(self.store, deadline_id)):
                return False
            case_id = self.open_for(deadline)
            case = self.store.case(case_id)
        if case["status"] == "closed":
            return False
        notebook = json.loads(case["notebook"])
        if any(old["kind"] == note["kind"] and old["quote"] == note["quote"] for old in notebook):
            return True
        if case["status"] == "working" or case["id"] == self._running:
            # The running case holds its own notebook and would write over this one: add it when it's done.
            self._pending.setdefault(case["id"], []).append((deadline_id, note, why))
            return True
        # What was missing may be exactly what just arrived ("the questions weren't found"): those notes go, and the
        # case runs again, so it says again whatever is still missing. Kept, they'd contradict the kit's new line.
        notebook = [old for old in notebook if old["kind"] != "missing"]
        notebook.append({**note})
        for n, old in enumerate(notebook, start=1):
            old["n"] = n
        self.store.update_case(case["id"], self.clock.now(), notebook=notebook, status="stale", reason=why)
        self._enqueue(case["id"])
        return True

    def sweep(self) -> list[int]:
        """At start: open a case for every deadline that wants one and has none, and pick up cases the
        last run left unfinished (open, waiting to run again, or cut off mid-run). Returns the queued ids."""
        queued = []
        now = self.clock.now()
        for deadline in self.store.all_deadlines():
            if self.store.case_for_deadline(deadline["id"]) is None and wants_case(
                deadline, now, _last_claim_at(self.store, deadline["id"])
            ):
                case_id = self.open_for(deadline)
                self._enqueue(case_id)
                queued.append(case_id)
        for case in self.store.all_cases():
            if case["status"] not in ("open", "stale", "working") or case["id"] in queued or case["id"] in self._queued:
                continue
            deadline = self.store.deadline(case["deadline_id"])
            if not wants_case(deadline, now, _last_claim_at(self.store, deadline["id"])):
                continue
            if case["status"] == "working":  # Homing stopped while this case was running
                self.store.update_case(case["id"], now, status="stale",
                                       reason="the last run was cut off before it finished")
            self._enqueue(case["id"])
            queued.append(case["id"])
        return queued

    async def work(self) -> None:
        """Live runs: cases run in the background, one at a time, while messages keep coming."""
        while True:
            case_id = await self.queue.get()
            try:
                await self._run_one(case_id)
            finally:
                self.queue.task_done()

    async def run_queued(self) -> None:
        """Replays: run every queued case now, before the next message. The case sees exactly the
        messages up to this point, so a replay gives the same steps every time, and recorded
        answers (mock mode) match."""
        while not self.queue.empty():
            case_id = self.queue.get_nowait()
            try:
                await self._run_one(case_id)
            finally:
                self.queue.task_done()

    async def _run_one(self, case_id: int) -> None:
        self._queued.discard(case_id)
        self._running = case_id
        try:
            await self.runner.run(case_id)
        except (BudgetExceeded, asyncio.CancelledError):
            raise  # the run's budget and the kill switch stop everything
        except Exception as error:  # one broken case must not stop the agent  # noqa: BLE001
            self.store.update_case(case_id, self.clock.now(), status="failed", reason=repr(error)[:200])
            if self.trace is not None:
                self.trace.emit("case_blocked", f"case {case_id} failed: {repr(error)[:160]}", case_id=case_id,
                                status="failed")
        finally:
            self._running = None
        for deadline_id, note, why in self._pending.pop(case_id, []):  # what arrived while it ran
            self.add_work(deadline_id, note, why)
