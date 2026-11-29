"""`homing case`: list, run and show cases (one per test, exam or assignment)."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from homing.audit.killswitch import StopActive, ensure_not_stopped, wait_for_stop
from homing.audit.trace import Trace, new_run_id
from homing.clock import RealClock
from homing.config import load_settings
from homing.store.repo import Store


def list_() -> int:
    from homing.agent.case_desk import _last_claim_at, wants_case
    from homing.agent.messages import title

    settings = load_settings()
    tz = ZoneInfo(settings.timezone)
    store = Store.open(settings.db_path)
    try:
        now = datetime.now(UTC)
        cases = store.all_cases()
        print(f"Cases ({len(cases)})")
        for case in cases:
            due = _due(case["planning_due_at"], tz)
            kit = f" · kit: {case['kit_path']}" if case["kit_path"] else ""
            print(f"  [{case['id']}] {title(case['course'], case['item'])}, {due} · {case['status']}{kit}")
        waiting = [d for d in store.all_deadlines() if store.case_for_deadline(d["id"]) is None
                   and wants_case(d, now, _last_claim_at(store, d["id"]))]
        if waiting:
            print("Deadlines that will get a case (homing case run --all):")
            for deadline in waiting:
                print(f"  deadline {deadline['id']}: {title(deadline['course'], deadline['item'])}, "
                      f"{_due(deadline['planning_due_at'], tz)} · {deadline['status']}")
        return 0
    finally:
        store.close()


def run(case_ids: list[int], *, deadline_ids: list[int], all_due: bool, mock: bool, notify: str) -> int:
    from homing.agent.alerts import alert_if_needed
    from homing.agent.case_desk import CaseDesk
    from homing.agent.cases import CaseRunner
    from homing.agent.deadlines import DeadlineBook
    from homing.llm.gateway import BudgetExceeded, Gateway
    from homing.tools.calendar import Calendar
    from homing.tools.notify import ConsoleNotifier

    settings = load_settings()
    try:
        ensure_not_stopped(settings.stop_file)
    except StopActive as stop:
        print(stop)
        return 1
    if not mock and not settings.model_api_key:
        print("Cases need a model: set MODEL_API_KEY in .env, or use --mock to replay recorded answers.")
        return 1
    tz = ZoneInfo(settings.timezone)
    clock = RealClock()
    store = Store.open(settings.db_path)
    run_id = new_run_id()
    trace = Trace(settings.traces_dir / f"{run_id}.jsonl", run_id, clock)
    store.start_run(run_id, datetime.now(UTC), trace.path)
    trace.emit("run_started", "Cases" + (" (mock: recorded answers only)" if mock else ""), mode="cases", mock=mock)
    status, reason = "finished", "cases done"

    async def go() -> tuple[str, str]:
        gateway = Gateway(base_url=settings.model_base_url, api_key=settings.model_api_key, store=store, trace=trace,
                          run_id=run_id, token_budget=settings.token_budget, mock=mock)
        client = None
        if notify == "telegram":
            from homing.sources.telegram import TelegramClient
            from homing.tools.notify import Notifier

            client = TelegramClient(settings.telegram_bot_token)
            notifier = Notifier(client, settings.student_telegram_id, store, trace, clock, tz, run_id=run_id)
        else:
            notifier = ConsoleNotifier(store, trace, clock, tz, run_id=run_id)
        book = DeadlineBook(store, trace, clock, Calendar(settings.calendar_path, settings.home, store), tz)

        async def on_change(change) -> None:
            await alert_if_needed(change, store, notifier, clock, tz)

        runner = CaseRunner(store, gateway, trace, clock, tz, model=settings.model_judge,
                            library_root=settings.library_dir, book=book, notifier=notifier, on_change=on_change)
        desk = CaseDesk(store, runner, clock, trace)
        todo = list(case_ids)
        for deadline_id in deadline_ids:
            deadline = store.deadline(deadline_id)
            if deadline is None:
                print(f"No deadline {deadline_id}. See: homing deadlines")
                continue
            todo.append(desk.open_for(deadline))
        if all_due:
            todo += desk.sweep()
        if not todo:
            print("No cases to run. See: homing case list")
            return "finished", "nothing to run"

        async def work() -> None:
            for case_id in dict.fromkeys(todo):
                case = store.case(case_id)
                if case is None:
                    print(f"No case {case_id}.")
                    continue
                print(f"Case {case_id}: working (follow it live with: homing watch)", flush=True)
                result = await runner.run(case_id)
                print(f"Case {case_id}: {result.status} after {result.steps} steps, {result.tokens:,} tokens. "
                      f"{result.reason}" + (f"\n  kit: {result.kit_path}" if result.kit_path else ""))

        task = asyncio.create_task(work(), name="cases")
        stopper = asyncio.create_task(wait_for_stop(settings.stop_file), name="kill-switch")
        try:
            done, _ = await asyncio.wait({task, stopper}, return_when=asyncio.FIRST_COMPLETED)
            if stopper in done:
                return "stopped", stopper.result()
            error = task.exception()
            if isinstance(error, BudgetExceeded):
                return "stopped", f"token budget: {error}"
            if error is not None:
                return "failed", repr(error)
            return "finished", f"{len(todo)} case(s)"
        finally:
            for each in (task, stopper):
                each.cancel()  # cancel, don't finish: a pending model call is dropped
            await asyncio.gather(task, stopper, return_exceptions=True)
            await gateway.aclose()
            if client is not None:
                await client.aclose()

    try:
        status, reason = asyncio.run(go())
        if status != "finished":
            print(f"Run {status}: {reason}")
        return 0 if status == "finished" else 1
    finally:
        trace.emit("run_stopped" if status == "stopped" else f"run_{status}", reason)
        store.end_run(run_id, datetime.now(UTC), status, reason)
        trace.close()
        store.close()


def show(case_id: int, *, kit: bool, mask: bool = False) -> int:
    """The case file: goal, plan, every step with its reason and result, the notebook, the kit.

    With mask, every sender Homing has seen becomes 'Person NN' and name-like words are
    hidden, so the case file can be shown on screen or in a video.
    """
    from pathlib import Path

    from homing.agent.messages import title
    from homing.privacy import Masker

    settings = load_settings()
    tz = ZoneInfo(settings.timezone)
    store = Store.open(settings.db_path)
    masker = Masker()
    if mask:
        for name in store.senders():
            masker.add_name(name)

    def out(text: str = "") -> None:
        print(masker.mask(text) if mask else text)

    try:
        case = store.case(case_id)
        if case is None:
            print(f"No case {case_id}. See: homing case list")
            return 1
        deadline = store.deadline(case["deadline_id"])
        out(f"# Case {case_id}: {title(deadline['course'], deadline['item'])}")
        out(f"Goal: {case['goal']}")
        out(f"Status: {case['status']}" + (f" ({case['reason']})" if case["reason"] else "")
            + f" · runs {case['runs']} · {case['tokens']:,} tokens")
        out(f"Deadline: {_due(deadline['planning_due_at'], tz)} · {deadline['status']}")
        plan = json.loads(case["plan"])
        if plan:
            out("\n## Plan")
            out("\n".join(f"{i}. {step}" for i, step in enumerate(plan, 1)))
        out("\n## Steps")
        for step in store.case_steps(case_id):
            mark = "✓" if step["ok"] else "✗"
            first = step["result"].split("\n", 1)[0][:160]
            out(f"[run {step['run']}, step {step['n']}] {mark} {step['tool']}: {first}")
            if step["thought"]:
                out(f"    why: {step['thought']}")
        out("\n## Notebook (every quote checked against its source)")
        for note in json.loads(case["notebook"]):
            body = f"\"{note['quote'][:160]}\"" if note["quote"] else note["text"]
            out(f"{note['n']}. {note['kind']}: {body}" + (f" ({note['label']})" if note["label"] else ""))
        if case["kit_path"]:
            out(f"\nKit: {case['kit_path']}")
            if kit:
                out("\n" + Path(case["kit_path"]).read_text(encoding="utf-8"))
        return 0
    finally:
        store.close()


def _due(stamp: str | None, tz) -> str:
    if not stamp:
        return "no date yet"
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(tz).strftime("%a %d %b %H:%M")
