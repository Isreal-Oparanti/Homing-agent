"""Cases: for each test, exam or assignment, the planner works towards one goal, step by step.

See docs/steps/16-cases.md. A pipeline runs the same steps on every message; a case is
given a goal ("the student walks into the CSC 505 test prepared") and works out its own
steps. Each step, the model (the planner) reads the case so far and picks one tool; code
runs it, checks the result, and records it. Limits are in code:
- at most MAX_STEPS steps and TOKEN_CAP tokens a run;
- the kill switch cancels a case mid-step, and its notebook is kept;
- the study kit is written by code from the checked notebook (agent/kit.py).
When the deadline changes, the case runs again, keeps its notebook, and updates the kit.
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, tzinfo
from pathlib import Path

from homing.agent import messages
from homing.agent.case_tools import CaseTools, Outcome
from homing.agent.deadlines import Change, DeadlineBook
from homing.agent.kit import counts, write_kit
from homing.audit.trace import Trace
from homing.clock import Clock
from homing.llm.gateway import BudgetExceeded, Gateway, ModelError
from homing.llm.schemas import CASE_SCHEMA
from homing.privacy import Masker
from homing.reading.notes import one_line
from homing.reading.pages import label
from homing.store.repo import Store
from homing.verify.injection import screen

PROMPT = (Path(__file__).resolve().parent.parent / "llm" / "prompts" / "case.md").read_text(encoding="utf-8")
MAX_STEPS = 12
TOKEN_CAP = 150_000
OPEN_WITHIN = timedelta(days=21)
STUDY_WORK = {
    "test", "exam", "quiz", "assignment", "project", "presentation", "practical", "lab report",
    "practical report", "term paper", "essay", "seminar", "tutorial", "defence", "report",
}
RECENT_RESULTS_CHARS = 4000
SEEN_SHOWN = 30
NUDGE_AFTER = 4  # research steps in a row without a new note
RETRY_NOTE = "\n\n(Your last answer couldn't be used: it wasn't JSON in the required shape. Answer with JSON only.)"
_BASIS = {"first_hand": "was there", "passed_on": "passing it on", "document": "has the document",
          "unknown": "no source given"}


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


@dataclass(frozen=True)
class CaseResult:
    case_id: int
    status: str  # ready, blocked, failed, stopped
    steps: int
    tokens: int
    kit_path: Path | None
    reason: str


class CaseRunner:
    def __init__(
        self,
        store: Store,
        gateway: Gateway,
        trace: Trace | None,
        clock: Clock,
        tz: tzinfo,
        *,
        model: str,
        library_root: Path,
        book: DeadlineBook | None = None,
        notifier=None,
        on_change: Callable[[Change], Awaitable[None]] | None = None,
        max_steps: int = MAX_STEPS,
        token_cap: int = TOKEN_CAP,
    ) -> None:
        self.store = store
        self.gateway = gateway
        self.trace = trace
        self.clock = clock
        self.tz = tz
        self.model = model
        self.library_root = library_root
        self.book = book
        self.notifier = notifier
        self.on_change = on_change
        self.max_steps = max_steps
        self.token_cap = token_cap

    def _emit(self, type_: str, summary: str, **detail: object) -> None:
        if self.trace is not None:
            self.trace.emit(type_, summary, **detail)

    async def run(self, case_id: int) -> CaseResult:
        case = self.store.case(case_id)
        deadline = self.store.deadline(case["deadline_id"])
        name = messages.title(deadline["course"], deadline["item"])
        run = case["runs"] + 1
        why_again = case["reason"] if case["status"] == "stale" else ""
        notebook: list[dict] = json.loads(case["notebook"])
        plan: list[str] = json.loads(case["plan"]) if run > 1 else []
        tokens = case["tokens"]
        self.store.update_case(case_id, self.clock.now(), status="working", runs=run)
        self._emit("case_started", f"case {case_id}: {name}. Goal: {case['goal']}", case_id=case_id,
                   deadline_id=deadline["id"], run=run, notebook=len(notebook), why=why_again or None)

        masker = Masker()
        tools = CaseTools(self.store, masker, self.tz, deadline=deadline, notebook=notebook, book=self.book,
                          now=self.clock.now())
        history: list[tuple[int, str, Outcome]] = []
        refused: dict[str, tuple] = {}  # a refused step is turned away if repeated with nothing changed
        ended, reason = "steps", f"used all {self.max_steps} steps"
        run_tokens = 0
        try:
            for step in range(1, self.max_steps + 1):
                state = self._state(case_id, case["goal"], tools, plan, history, step, run, why_again)
                answer, problem = None, ""
                for attempt in (1, 2):  # one unusable answer doesn't end the case (it did in the first real run)
                    content = state if attempt == 1 else state + RETRY_NOTE
                    try:
                        answer = await self.gateway.complete(
                            purpose="case", model=self.model,
                            messages=[{"role": "system", "content": PROMPT}, {"role": "user", "content": content}],
                            schema=CASE_SCHEMA, schema_name="case_step", max_tokens=8000,
                        )
                        break
                    except BudgetExceeded:
                        raise
                    except ModelError as error:
                        problem = str(error)[:160]
                        self._emit("tool_error", f"the planner's answer was unusable ({problem})"
                                   + (", asking again" if attempt == 1 else ""), tool="case.planner",
                                   case_id=case_id, step=step, attempt=attempt)
                if answer is None:
                    ended, reason = "failed", f"the model failed twice on step {step}: {problem}"
                    break
                run_tokens += answer.prompt_tokens + answer.completion_tokens
                data = masker.unmask(answer.data)
                new_plan = [_shown(line, 140) for line in data.get("plan", [])][:7]
                if new_plan and new_plan != plan:
                    plan = new_plan
                    self._emit("case_plan", "plan: " + " · ".join(f"{i}) {p}" for i, p in enumerate(plan, 1)),
                               case_id=case_id, plan=plan)
                thought = _shown(data.get("thought", ""), 300)
                action = data.get("action", {})
                tool = action.get("tool", "")
                self._emit("case_step", thought or "(no reason given)", case_id=case_id, step=step, tool=tool)
                self._emit("tool_call", f"{tool} {_args(action)}".strip(), tool=f"case.{tool}", case_id=case_id,
                           step=step, args=_args_detail(action))
                signature = json.dumps({"tool": tool, **_args_detail(action)}, sort_keys=True, ensure_ascii=False)
                # What could change a refusal: the notebook, where it has searched, what it has found, the claims.
                stamp = (len(notebook), tuple(sorted(tools.searched_where)), len(tools.seen),
                         len(self.store.claims_for(deadline["id"])))
                if signature in refused and refused[signature][2] == stamp:
                    first, why, _ = refused[signature]
                    outcome = Outcome(False, f"You tried exactly this at step {first}, and it was refused: {why} "
                                             "Nothing has changed since. Do something different.",
                                      "refused again: the same step, nothing changed")
                else:
                    outcome = tools.run(action)
                    if not outcome.ok:
                        refused[signature] = (step, outcome.seen, stamp)
                self._emit("tool_result" if outcome.ok else "tool_error", outcome.summary, tool=f"case.{tool}",
                           case_id=case_id, step=step, **_trim(outcome.detail))
                self.store.add_case_step(case_id, run=run, n=step, thought=thought, tool=tool,
                                         args=_args_detail(action), ok=outcome.ok, result=outcome.seen,
                                         at=self.clock.now())
                history.append((step, tool, outcome))
                self.store.update_case(case_id, self.clock.now(), plan=plan, notebook=notebook,
                                       tokens=tokens + run_tokens)
                if outcome.change is not None and self.on_change is not None:
                    await self.on_change(outcome.change)
                if outcome.done:
                    ended = outcome.done
                    reason = outcome.detail.get("reason", "") if ended == "give_up" else "the planner finished"
                    break
                if run_tokens >= self.token_cap:
                    ended, reason = "tokens", f"used this run's {self.token_cap:,} tokens"
                    break
        except asyncio.CancelledError:
            self.store.update_case(case_id, self.clock.now(), status="stopped", plan=plan, notebook=notebook,
                                   reason="stopped by the kill switch", tokens=tokens + run_tokens)
            self._emit("case_stopped", f"case {case_id} stopped mid-step; its notebook is kept", case_id=case_id)
            raise
        return await self._close(case_id, deadline, name, notebook, plan, history, ended, reason, run,
                                 tokens + run_tokens)

    async def _close(self, case_id, deadline, name, notebook, plan, history, ended, reason, run, tokens) -> CaseResult:
        deadline = self.store.deadline(deadline["id"])  # the case may have changed it
        found = any(note["kind"] != "missing" for note in notebook)
        steps = len(self.store.case_steps(case_id))
        if ended in ("finish", "steps", "tokens") and found:
            before = _kit_body(self.store.case(case_id)["kit_path"])
            md_path, pdf_path = write_kit(self.library_root, case_id, deadline, notebook, steps, self.tz,
                                          self.clock.now(), run)
            status = "ready"
            self.store.update_case(case_id, self.clock.now(), status=status, plan=plan, notebook=notebook,
                                   kit_path=str(md_path), reason=reason, tokens=tokens)
            unchanged = before is not None and before == _kit_body(str(md_path))
            self._emit("case_ready", f"{name}: study kit ready, {len(notebook)} checked notes, "
                                     f"{len(history)} steps this run" + (", unchanged, so not sent again" if unchanged else ""),
                       case_id=case_id, kit=str(md_path), pdf=str(pdf_path), why_ended=reason, tokens=tokens,
                       unchanged=unchanged)
            if not unchanged:  # a run that found nothing new doesn't message the student again
                await self._tell_student(case_id, deadline, name, notebook, pdf_path, updated=run > 1)
            return CaseResult(case_id, status, len(history), tokens, md_path, reason)
        status = "failed" if ended == "failed" else "blocked"
        if not found and ended != "failed":
            reason = reason if ended == "give_up" else f"nothing checked was found ({reason})"
        self.store.update_case(case_id, self.clock.now(), status=status, plan=plan, notebook=notebook,
                               reason=reason, tokens=tokens)
        self._emit("case_blocked", f"{name}: {status}, {reason}", case_id=case_id, status=status)
        if self.notifier is not None and status == "blocked":
            await self.notifier.send(messages.case_stuck(name, reason), kind="kit")
        return CaseResult(case_id, status, len(history), tokens, None, reason)

    async def _tell_student(self, case_id, deadline, name, notebook, pdf_path, *, updated: bool) -> None:
        if self.notifier is None:
            return
        if deadline["planning_due_at"]:
            due = messages.when(datetime.fromisoformat(deadline["planning_due_at"].replace("Z", "+00:00")),
                                self.tz, self.clock.now())
        else:
            due = "no date yet"
        text = messages.kit_ready(name, due, deadline["status"] == "settled", counts(notebook), updated=updated,
                                  attached=True, case_id=case_id)
        if await self.notifier.send(text, kind="kit"):
            await self.notifier.send_document(pdf_path, root=self.library_root, caption=f"{name}: study kit")

    # What the planner reads each step

    def _state(self, case_id, goal, tools: CaseTools, plan, history, step, run, why_again) -> str:
        deadline = tools.deadline
        now = self.clock.now()
        name = messages.title(deadline["course"], deadline["item"])
        lines = [f"CASE {case_id}: {name}", f"Goal: {goal}.", f"Now: {now.astimezone(self.tz):%a %d %b %Y %H:%M}."]
        if deadline["planning_due_at"]:
            due = datetime.fromisoformat(deadline["planning_due_at"].replace("Z", "+00:00"))
            lines.append(f"Planning date: {due.astimezone(self.tz):%a %d %b %Y %H:%M} (status: {deadline['status']}).")
        else:
            lines.append("No date yet.")
        if run > 1 and why_again:
            lines.append(f"This case ran before. It's running again because {why_again}. "
                         "The notebook below is kept: check what changed, then finish.")

        lines += ["", "Dates and claims so far (each is already counted; add_evidence is only for sources not listed here):"]
        claims = self.store.claims_for(deadline["id"])[-10:]
        for claim in claims:
            due = (datetime.fromisoformat(claim["due_at"].replace("Z", "+00:00")).astimezone(self.tz)
                   .strftime("%a %d %b %Y %H:%M") if claim["due_at"] else "no date")
            rep = tools.people.tag(claim["sender"])
            lines.append(f"- [{claim['message_id']}] {tools.sender(claim['sender'])}{rep}, "
                         f"{_BASIS.get(claim['basis'], claim['basis'])}, {claim['channel']}: "
                         f"\"{tools.chat(claim['quote'][:200])}\" -> {due}")
        if not claims:
            lines.append("- none")

        timetable = [c for c in self.store.get_profile("timetable", []) if c.get("course") == deadline["course"]]
        if timetable:
            lines += ["", "Classes: " + "; ".join(f"{c['day']} {c['start']}–{c['end']} at {c['venue']}" for c in timetable)]

        lines += ["", f"Library for {deadline['course']} (current versions):"]
        files = self.store.latest_materials(deadline["course"], limit=12)
        for row in files:
            notes = self.store.notes_for(row["id"]) if row["read_status"] == "read" else None
            about = one_line(notes, row["page_unit"], row["page_count"] or 0) if row["read_status"] == "read" \
                else f"not read: {row['read_reason'] or 'not read yet'}"
            unit = row["page_unit"] or "page"
            topics = "; ".join(f"{t['name']} ({label(unit, t['pages'])})" for t in (notes or {}).get("topics", [])[:8])
            lines.append(f"- [file {row['id']}] {row['display_name']}: {about}" + (f". Topics: {topics}" if topics else ""))
        if not files:
            lines.append("- nothing filed for this course yet (other courses' files can still be searched)")

        lines += ["", f"Notebook ({len(tools.notebook)} notes):"]
        for note in tools.notebook:
            source = note.get("source") or {}
            if source.get("message_id"):
                message = self.store.message(source["message_id"])
                if message is not None:
                    tools.sender(message.sender)
            label_text = tools.chat(note["label"]) if source.get("message_id") else note["label"]
            body = f"\"{tools.chat(note['quote'][:160])}\"" if note["quote"] else note["text"]
            extra = f" [{note['text']}]" if note["quote"] and note["text"] else ""
            lines.append(f"{note['n']}. {note['kind']}: {body}{extra} ({label_text})")
        if not tools.notebook:
            lines.append("- empty")

        if tools.seen:
            shown = list(tools.seen.values())[-SEEN_SHOWN:]
            lines += ["", f"Everything your searches have found this run ({len(tools.seen)}, newest last):"] + shown
        if plan:
            lines += ["", "Your plan so far:"] + [f"{i}. {p}" for i, p in enumerate(plan, 1)]
        if history:
            lines += ["", "Steps this run:"] + [f"[{n}] {tool}: {outcome.summary}" for n, tool, outcome in history]
            streak = 0
            for _, tool, outcome in reversed(history):
                if tool == "note" and outcome.ok:
                    break
                if tool in ("search_messages", "search_library", "read_pages"):
                    streak += 1
            if streak >= NUDGE_AFTER:
                lines += ["", f"You've taken {streak} research steps since your last note. Note what's useful "
                              "from what you've found now, note what's missing, or finish."]
            recent, used = [], 0
            for n, tool, outcome in reversed(history[-2:]):
                if used + len(outcome.seen) > RECENT_RESULTS_CHARS:
                    break
                recent.insert(0, f"[{n}] {outcome.seen}")
                used += len(outcome.seen)
            lines += ["", "Latest results:"] + recent
        lines += ["", f"Step {step} of {self.max_steps}. Choose the next action."]
        return "\n".join(lines)


class CaseDesk:
    """Opens a case when a deadline needs one, runs it again when its deadline changes, one at a time."""

    def __init__(self, store: Store, runner: CaseRunner, clock: Clock, trace: Trace | None) -> None:
        self.store = store
        self.runner = runner
        self.clock = clock
        self.trace = trace
        self.queue: asyncio.Queue[int] = asyncio.Queue()
        self._queued: set[int] = set()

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
        if case["status"] in ("ready", "blocked", "failed", "stopped"):
            why = f"the deadline changed (now {change.decision.status})"
            self.store.update_case(case["id"], self.clock.now(), status="stale", reason=why)
            self._enqueue(case["id"])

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
        try:
            await self.runner.run(case_id)
        except (BudgetExceeded, asyncio.CancelledError):
            raise  # the run's budget and the kill switch stop everything
        except Exception as error:  # one broken case must not stop the agent  # noqa: BLE001
            self.store.update_case(case_id, self.clock.now(), status="failed", reason=repr(error)[:200])
            if self.trace is not None:
                self.trace.emit("case_blocked", f"case {case_id} failed: {repr(error)[:160]}", case_id=case_id,
                                status="failed")


def _kit_body(path: str | None) -> str | None:
    """A kit's words without its 'Put together on…' footer, to tell whether a re-run changed anything."""
    if not path or not Path(path).exists():
        return None
    return "\n".join(line for line in Path(path).read_text(encoding="utf-8").splitlines()
                     if not line.startswith("Put together by Homing"))


def _shown(text: object, limit: int) -> str:
    """The planner's own words, as shown in the trace and the case file: short, and never instructions."""
    clean = " ".join(str(text).split())[:limit]
    return "(hidden: read like instructions to an AI)" if screen(clean) else clean


def _args_detail(action: dict) -> dict:
    return {key: value for key, value in action.items() if key != "tool" and value not in ("", 0, [], None, "none")}


def _args(action: dict) -> str:
    detail = _args_detail(action)
    parts = []
    for key in ("query", "material_id", "pages", "message_id", "note_kind", "due_text"):
        if key in detail:
            parts.append(f"{key}={detail[key]!r}" if isinstance(detail[key], str) else f"{key}={detail[key]}")
    return " ".join(parts)[:160]


def _trim(detail: dict) -> dict:
    out = {}
    for key, value in detail.items():
        if key == "note" and isinstance(value, dict):
            out["note"] = {k: value[k] for k in ("n", "kind", "text") if k in value}
        else:
            out[key] = value
    return out
