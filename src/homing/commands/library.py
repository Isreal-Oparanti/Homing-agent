"""Commands for the library and search: add, read, show, list, and `homing search`."""

from __future__ import annotations

import asyncio
import sys
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from homing.audit.killswitch import StopActive, ensure_not_stopped, wait_for_stop
from homing.audit.trace import Trace, new_run_id
from homing.clock import RealClock
from homing.config import Settings, load_settings
from homing.store.repo import Store


def _start_run(settings: Settings, store: Store, what: str) -> tuple[str, Trace]:
    run_id = new_run_id()
    trace = Trace(settings.traces_dir / f"{run_id}.jsonl", run_id, RealClock())
    store.start_run(run_id, datetime.now(UTC), trace.path)
    trace.emit("run_started", what, mode="library")
    return run_id, trace


def _end_run(store: Store, trace: Trace, run_id: str, status: str, reason: str) -> None:
    trace.emit("run_stopped" if status == "stopped" else f"run_{status}", reason)
    store.end_run(run_id, datetime.now(UTC), status, reason)
    trace.close()


def _notes_for(settings: Settings, store: Store, trace: Trace, run_id: str, shelf, material_ids: list[int]) -> tuple[str, str]:
    """Write notes for these files, one at a time, with the kill switch watching. Returns (status, reason)."""
    from homing.llm.gateway import BudgetExceeded, Gateway

    if not material_ids:
        return "finished", "no files need notes"
    if not settings.model_api_key:
        print("  Notes need a model: set MODEL_API_KEY in .env. The files are read and searchable already.")
        return "finished", "no model key, notes skipped"
    ensure_not_stopped(settings.stop_file)

    async def work() -> None:
        gateway = Gateway(base_url=settings.model_base_url, api_key=settings.model_api_key, store=store,
                          trace=trace, run_id=run_id, token_budget=settings.token_budget)
        try:
            for material_id in material_ids:
                row = store.material(material_id)
                print(f"  notes: {row['display_name']} …", flush=True)
                notes = await shelf.take_notes(material_id, gateway, settings.model_judge)
                if notes is None:
                    print("    failed; see the trace")
                else:
                    print(f"    {len(notes.topics)} topics, {len(notes.key_terms)} key terms, "
                          f"{len(notes.stressed)} marked important; {len(notes.dropped)} thrown away by the checks")
        finally:
            await gateway.aclose()

    async def race() -> tuple[str, str]:
        task = asyncio.create_task(work(), name="notes")
        stopper = asyncio.create_task(wait_for_stop(settings.stop_file), name="kill-switch")
        done, _ = await asyncio.wait({task, stopper}, return_when=asyncio.FIRST_COMPLETED)
        for each in (task, stopper):
            each.cancel()  # cancel, don't finish: a pending model call is dropped
        await asyncio.gather(task, stopper, return_exceptions=True)
        if stopper in done:
            return "stopped", stopper.result()
        error = task.exception()
        if isinstance(error, BudgetExceeded):
            return "stopped", f"token budget: {error}"
        if error is not None:
            raise error
        return "finished", f"notes for {len(material_ids)} file(s)"

    return asyncio.run(race())


def add(files: list[str], *, course: str, notes: bool) -> int:
    from homing.agent.sort import normalize_course
    from homing.tools.library import Library
    from homing.verify.policy import GuardBlocked

    settings = load_settings()
    store = Store.open(settings.db_path)
    run_id, trace = _start_run(settings, store, f"library add: {len(files)} file(s)")
    status, reason = "finished", f"{len(files)} file(s)"
    try:
        shelf = Library(settings.library_dir, store, trace, RealClock())
        code = normalize_course(course) if course else ""
        failures, to_note = 0, []
        for name in files:
            path = Path(name)
            if not path.is_file():
                print(f"  not a file: {name}", file=sys.stderr)
                failures += 1
                continue
            try:
                filed = shelf.file(path, course=code)
            except GuardBlocked as blocked:
                print(f"  refused: {blocked.reason}")
                failures += 1
                continue
            print(f"  {path.name}: {filed.summary()}")
            if filed.status != "repeat" and filed.reading is not None and filed.reading.status == "read":
                to_note.append(filed.material_id)
        if notes:
            status, reason = _notes_for(settings, store, trace, run_id, shelf, to_note)
        return 1 if failures else 0
    except StopActive as stop:
        print(f"  {stop}")
        status, reason = "stopped", "kill switch on"
        return 1
    finally:
        _end_run(store, trace, run_id, status, reason)
        store.close()


def read(*, notes: bool) -> int:
    """Read files filed before reading existed, then (with --notes) write any missing notes."""
    from homing.tools.library import Library

    settings = load_settings()
    store = Store.open(settings.db_path)
    run_id, trace = _start_run(settings, store, "library read")
    status, reason = "finished", "read the library"
    try:
        shelf = Library(settings.library_dir, store, trace, RealClock())
        rows = store.materials_to_read()
        for row in rows:
            filed = shelf.read_existing(row)
            print(f"  {row['display_name']}: {filed.summary()}")
        if not rows:
            print("  Every file is read already.")
        if notes:
            status, reason = _notes_for(settings, store, trace, run_id, shelf,
                                        [row["id"] for row in store.materials_without_notes()])
        return 0
    except StopActive as stop:
        print(f"  {stop}")
        status, reason = "stopped", "kill switch on"
        return 1
    finally:
        _end_run(store, trace, run_id, status, reason)
        store.close()


def list_() -> int:
    from homing.reading.notes import one_line

    settings = load_settings()
    store = Store.open(settings.db_path)
    try:
        rows = store.all_materials()
        if not rows:
            print("The library is empty.")
        current = None
        for row in rows:
            if row["course"] != current:
                current = row["course"]
                print(current)
            if row["read_status"] == "read":
                what = one_line(store.notes_for(row["id"]), row["page_unit"], row["page_count"])
                what += ", notes ✓" if row["has_notes"] else ", no notes yet"
            elif row["read_status"]:
                what = f"not read: {row['read_reason']}"
            else:
                what = "not read yet (homing library read)"
            posted = f", posted {row['times_posted']} times" if row["times_posted"] > 1 else ""
            replaced = " (replaced by a newer version)" if row["replaced_by"] else ""
            print(f"  {row['display_name']}: {what}{posted}{replaced}")
        return 0
    finally:
        store.close()


def show(name: str) -> int:
    """A file's notes, as filed next to it, or what Homing knows if there are none yet."""
    from homing.tools.library import Library

    settings = load_settings()
    store = Store.open(settings.db_path)
    try:
        wanted = name.casefold()
        rows = [r for r in store.all_materials() if wanted in r["display_name"].casefold() or str(r["id"]) == name]
        if not rows:
            print(f"Nothing in the library matches {name!r}. Try: homing library list")
            return 1
        shelf = Library(settings.library_dir, store, None)
        for row in rows[:3]:
            path = shelf.notes_path(row)
            if path.exists():
                print(path.read_text(encoding="utf-8"))
            else:
                state = row["read_status"] or "not read yet"
                print(f"# {row['display_name']}\n{row['course']} · {state}"
                      + (f", {row['page_count']} {row['page_unit']}(s)" if row["page_count"] else "")
                      + ". No notes yet: homing library read --notes")
                changes = shelf.changes_text(row)
                if changes:
                    print(changes)
            print()
        return 0
    finally:
        store.close()


def search(query: str, *, course: str, limit: int, mask: bool, where: str) -> int:
    """Search what's inside every file and every message Homing holds."""
    from homing.agent.sort import normalize_course
    from homing.privacy import Masker
    from homing.reading.pages import label

    settings = load_settings()
    tz = ZoneInfo(settings.timezone)
    store = Store.open(settings.db_path)
    try:
        code = normalize_course(course) if course else None
        found = False
        if where in ("all", "files"):
            pages = store.search_pages(query, limit=limit, course=code)
            numbers = Masker(name_runs=False)
            print(f"In your files ({len(pages)})")
            for hit in pages:
                found = True
                state = " (an older version)" if hit["replaced_by"] else ""
                print(f"  {hit['course']} · {hit['display_name']}, {label(hit['page_unit'] or 'page', hit['number'])}{state}")
                print(f"    {_one_line(numbers.mask(hit['snippet']) if mask else hit['snippet'])}")
        if where in ("all", "groups"):
            hits = store.search_messages(query, limit=limit)
            masker = Masker()
            if mask:
                for hit in hits:
                    masker.add_name(hit["sender"])
            print(f"In your groups ({len(hits)})")
            for hit in hits:
                found = True
                when = datetime.fromisoformat(hit["sent_at"].replace("Z", "+00:00")).astimezone(tz)
                sender = (masker.add_name(hit["sender"]) if mask else hit["sender"]) or "system"
                snippet = masker.mask(hit["snippet"]) if mask else hit["snippet"]
                print(f"  {hit['channel']} · {when:%a %d %b %Y %H:%M} · {sender}")
                print(f"    {_one_line(snippet)}")
        return 0 if found else 1
    finally:
        store.close()


def _one_line(text: str) -> str:
    return " ".join(text.split())[:220]
