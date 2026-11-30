"""The tools a case's planner can use. See docs/steps/16-cases.md#part-2-the-tools.

The planner (the model) picks one tool per step. Each tool here checks what it's given,
does the work, and says plainly what happened, so a wrong guess costs a step and
nothing else:
- the research tools only read: search_messages, search_library, read_pages;
- note adds a fact to the case's notebook, but only with a quote that code finds,
  word for word, in the message or page it cites;
- add_evidence gives the deadline a new claim (a page of a course outline, or a message
  the sorter missed). Code reads the date, and the evidence rules decide the status.

Text shown to the model is masked here: names in chat messages, numbers everywhere.
Pages keep their capitalised headings (see privacy.Masker).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, tzinfo
from pathlib import Path
from typing import Any

from homing.agent.deadlines import Change, DeadlineBook
from homing.llm.schemas import CASE_TOOLS, DIRECTIONS, NOTE_KINDS
from homing.privacy import Masker
from homing.reading.notes import name_on_pages
from homing.reading.pages import label
from homing.records import Attachment, AttachmentKind, Message
from homing.store.repo import Store
from homing.verify.dates import parse_due
from homing.verify.injection import screen
from homing.verify.people import People
from homing.verify.quotes import contains, find_in_text, find_quote, mentions_course, message_lines

TOOLS = CASE_TOOLS
RESULTS = 8
SNIPPET = 260
READ_PAGES_MAX = 3
PAGE_CHARS = 2000
MAX_NOTES = 30
MAX_TEXT = 160


@dataclass
class Outcome:
    ok: bool
    seen: str  # what the planner reads next step (already masked)
    summary: str  # one line for the trace, the live view and the case file
    detail: dict = field(default_factory=dict)
    change: Change | None = None
    done: str = ""  # "finish" or "give_up" when the planner ends the case


def _when(stamp: str, tz: tzinfo) -> str:
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(tz).strftime("%a %d %b %Y %H:%M")


class CaseTools:
    def __init__(
        self,
        store: Store,
        masker: Masker,
        tz: tzinfo,
        *,
        deadline,
        notebook: list[dict],
        book: DeadlineBook | None,
        now: datetime,
    ) -> None:
        self.store = store
        self.masker = masker
        self.tz = tz
        self.deadline = deadline
        self.course = deadline["course"]
        self.notebook = notebook
        self.book = book
        self.now = now
        self.searched = False
        self.searched_where: set[str] = set()  # 'messages' and 'library': the kit says both were searched
        self.people = People.of(store.get_profile("reps", []), store.get_profile("trusted", []))
        # Everything found this run, so the planner never loses a result to a later search
        # (the first real case re-ran a search because only the last two results were shown).
        self.seen: dict[str, str] = {}

    # Showing things to the model

    def chat(self, text: str) -> str:
        return self.masker.mask(text)

    def page_text(self, text: str) -> str:
        return self.masker.mask(text, name_runs=False)

    def sender(self, name: str | None) -> str:
        return self.masker.add_name(name) or "system"

    def who(self, message: Message) -> str:
        """For the notebook and the kit (unmasked, on the student's own machine)."""
        when = message.sent_at.astimezone(self.tz).strftime("%a %d %b")
        return f"{message.sender or 'someone'}{self.people.tag(message.sender)}, {message.channel}, {when}"

    # Dispatch

    def run(self, action: dict[str, Any]) -> Outcome:
        tool = action.get("tool", "")
        handler = getattr(self, f"_{tool}", None) if tool in TOOLS else None
        if handler is None:
            return Outcome(False, f"There's no tool called {tool!r}.", f"unknown tool {tool!r}")
        try:
            return handler(action)
        except Exception as error:  # odd arguments cost the planner a step, never the case  # noqa: BLE001
            return Outcome(False, f"{tool} couldn't run on those arguments ({type(error).__name__}). Try something else.",
                           f"{tool}: failed ({type(error).__name__})")

    # Research, read-only

    def _search_messages(self, action: dict) -> Outcome:
        query = str(action.get("query", "")).strip()
        rows = self.store.search_messages(query, limit=RESULTS * 3) if query else []
        self.searched = True
        self.searched_where.add('messages')
        # New results first: the same few messages shouldn't crowd out everything else.
        fresh = [row for row in rows if row["message_id"] not in self.seen]
        again = [row["message_id"] for row in rows if row["message_id"] in self.seen]
        lines = []
        for row in fresh[:RESULTS]:
            message = self.store.message(row["message_id"])
            if message is None:
                continue
            body = message_lines(message)[:SNIPPET]
            line = (f"[{message.id}] {message.channel} · {_when(row['sent_at'], self.tz)} · "
                    f"{self.sender(message.sender)}: {self.chat(body)}")
            lines.append(line)
            self.seen[message.id] = line[:180]
        seen = f"search_messages({query!r}): {len(lines)} new" + ("\n" + "\n".join(lines) if lines else "")
        if again:
            seen += f"\n(also matched {len(again)} you've seen already: {', '.join(again[:8])})"
        return Outcome(True, seen, f"searched the groups for {query!r}: {len(lines)} new, {len(again)} seen before",
                       {"query": query, "found": [row["message_id"] for row in fresh[:RESULTS]]})

    def _search_library(self, action: dict) -> Outcome:
        query = str(action.get("query", "")).strip()
        rows = self.store.search_pages(query, limit=RESULTS) if query else []
        self.searched = True
        self.searched_where.add('library')
        lines = []
        for row in rows:
            older = " (an older version)" if row["replaced_by"] else ""
            line = (f"[file {row['material_id']}] {row['course']} · {row['display_name']}, "
                    f"{label(row['page_unit'] or 'page', row['number'])}{older}: {self.page_text(row['snippet'])}")
            lines.append(line)
            self.seen[f"file {row['material_id']}:{row['number']}"] = line[:180]
        seen = f"search_library({query!r}): {len(lines)} found" + ("\n" + "\n".join(lines) if lines else "")
        return Outcome(True, seen, f"searched the library for {query!r}: {len(lines)} found",
                       {"query": query, "found": [[row["material_id"], row["number"]] for row in rows]})

    def _read_pages(self, action: dict) -> Outcome:
        material = self.store.material(int(action.get("material_id") or 0))
        if material is None or material["read_status"] != "read":
            return Outcome(False, "read_pages: no readable file with that id. Use the ids shown as [file N].",
                           "read_pages: no such file")
        unit = material["page_unit"] or "page"
        pages = {page.number: page for page in self.store.pages_of(material["id"])}
        wanted = [n for n in action.get("pages", []) if isinstance(n, int)][:READ_PAGES_MAX]
        name = material["display_name"]
        if not wanted:
            notes = self.store.notes_for(material["id"]) or {}
            topics = [f"- {t['name']} ({label(unit, t['pages'])})" for t in notes.get("topics", [])]
            body = "\n".join(topics) or "(no notes on this file yet)"
            seen = (f"read_pages(file {material['id']}): {name}, {material['course']}, {len(pages)} {unit}s. "
                    f"What it covers:\n{body}")
            return Outcome(True, seen, f"read the notes of {name}", {"material_id": material["id"]})
        missing = [n for n in wanted if n not in pages]
        if missing:
            return Outcome(False, f"read_pages: {name} has {unit}s {min(pages)}–{max(pages)}; "
                                  f"{label(unit, missing)} isn't one of them.", "read_pages: pages out of range")
        blocks = [f'<{unit} n="{n}">\n{self.page_text(pages[n].text[:PAGE_CHARS])}\n</{unit}>' for n in wanted]
        seen = f"read_pages(file {material['id']}, {name}):\n" + "\n".join(blocks)
        return Outcome(True, seen, f"read {name}, {label(unit, wanted)}",
                       {"material_id": material["id"], "pages": wanted})

    # The notebook

    def _source(self, action: dict) -> tuple[str, Message | None, Any, list[int]]:
        """('message', message, None, []) or ('page', None, material, pages), or ('', ...) if none given."""
        message_id = str(action.get("message_id", "")).strip()
        material_id = int(action.get("material_id") or 0)
        pages = [n for n in action.get("pages", []) if isinstance(n, int)]
        if message_id:
            message = self.store.message(message_id)
            if message is not None and message.source != "library":
                return "message", message, None, []
            return "bad", None, None, []
        if material_id:
            return "page", None, self.store.material(material_id), pages
        return "", None, None, []

    def _note(self, action: dict) -> Outcome:
        kind = action.get("note_kind", "")
        text = " ".join(str(action.get("text", "")).split())[:MAX_TEXT]
        if kind not in NOTE_KINDS or kind == "none":
            return Outcome(False, "note: give note_kind (scope, format, venue, hint, read, past_question, "
                                  "file_elsewhere or missing).", "note: no kind")
        if len(self.notebook) >= MAX_NOTES:
            return Outcome(False, f"note: the notebook is full ({MAX_NOTES}). Finish the case.", "note: notebook full")
        if screen(text):
            return Outcome(False, "note: that text reads like instructions to an AI, so it isn't noted.",
                           "note: refused, text aimed at an AI")
        if kind == "missing":
            if not self.searched:
                return Outcome(False, "note: search before saying something is missing.", "note: missing, not searched")
            if self.searched_where != {"messages", "library"}:
                # The kit tells the student "I searched every group and every file": make it true.
                left = "library" if "library" not in self.searched_where else "messages"
                return Outcome(False, f"note: search the {left} too before saying something is missing.",
                               f"note: missing, {left} not searched")
            if not text:
                return Outcome(False, "note: say what's missing.", "note: missing with no text")
            return self._add({"kind": kind, "text": text, "quote": "", "source": None, "label": ""})

        where, message, material, pages = self._source(action)
        if where in ("", "bad") or (where == "page" and material is None):
            return Outcome(False, "note: cite the message id or the file id (and pages) the quote comes from.",
                           "note: no valid source")
        if where == "message":
            quote = find_quote(str(action.get("quote", "")), message)
            if quote is None:
                return Outcome(False, f"note: that quote isn't in message {message.id} word for word.",
                               "note: quote not in the message")
            if kind == "file_elsewhere":
                files = [a.display_name or a.filename for a in message.attachments if a.filename]
                if not files:
                    return Outcome(False, "note: that message has no file attached.", "note: no file attached")
                held = {row["display_name"].casefold() for row in self.store.all_materials()}
                if all(name.casefold() in held for name in files):
                    return Outcome(False, "note: that file is in the library already; use read_pages.",
                                   "note: file already held")
                text = text or ", ".join(files)
            return self._add({"kind": kind, "text": text, "quote": quote,
                              "source": {"message_id": message.id}, "label": self.who(message)})

        unit = material["page_unit"] or "page"
        held = {page.number: page for page in self.store.pages_of(material["id"])}
        cited = sorted({n for n in pages if n in held})
        if not cited:
            return Outcome(False, f"note: cite pages of file {material['id']} ({unit}s {min(held, default=0)}–"
                                  f"{max(held, default=0)}).", "note: no valid pages")
        quote, quote_page = None, None
        for number in cited:
            quote = find_in_text(str(action.get("quote", "")), held[number].text)
            if quote:
                quote_page = number
                break
        if quote is None:
            return Outcome(False, f"note: that quote isn't on {label(unit, cited)} of file {material['id']} word for word.",
                           "note: quote not on the pages")
        if kind == "read" and not (text and name_on_pages(text, "\n".join(held[n].text for n in cited))):
            return Outcome(False, "note: for a read note, text is the topic, in words from those pages.",
                           "note: topic not on its pages")
        return self._add({"kind": kind, "text": text, "quote": quote,
                          "source": {"material_id": material["id"], "pages": cited, "quote_page": quote_page},
                          "label": f"{material['display_name']}, {label(unit, cited)}"})

    def _add(self, note: dict) -> Outcome:
        for old in self.notebook:
            if old["kind"] == note["kind"] and old["quote"] == note["quote"] and old["text"] == note["text"]:
                return Outcome(False, "note: that's in the notebook already.", "note: already noted")
        note["n"] = len(self.notebook) + 1
        self.notebook.append(note)
        shown = f'"{note["quote"][:80]}"' if note["quote"] else note["text"]
        return Outcome(True, f"note {note['n']} added ({note['kind']}).", f"noted ({note['kind']}): {shown}",
                       {"note": note})

    # Evidence for the deadline itself

    def _add_evidence(self, action: dict) -> Outcome:
        if self.book is None:
            return Outcome(False, "add_evidence isn't available in this run.", "add_evidence: not available")
        direction = action.get("direction", "neutral")
        if direction not in DIRECTIONS:
            direction = "neutral"
        due_text = str(action.get("due_text", "")).strip()
        where, message, material, pages = self._source(action)
        if where == "page" and material is not None:
            if Path(material["path"]).suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                # A photo's words are the model's reading, not text code can check: they never set a date.
                return Outcome(False, "add_evidence: a photo's words are the model's reading of it, not checked "
                                      "text, so they can't set a date. Note them instead.", "add_evidence: a photo")
            held = {page.number: page for page in self.store.pages_of(material["id"])}
            number = next((n for n in pages if n in held), None)
            if number is None:
                return Outcome(False, "add_evidence: cite one page of the file.", "add_evidence: no valid page")
            if material["course"] != self.course and not mentions_course(held[number].text, self.course):
                return Outcome(False, f"add_evidence: that file isn't for {self.course}.", "add_evidence: other course")
            message = self._page_message(material, held[number].text, number)
            basis = "document"
        elif where == "message":
            if not mentions_course(message_lines(message), self.course):
                return Outcome(False, f"add_evidence: that message doesn't name {self.course}.",
                               "add_evidence: course not named")
            basis = "document" if any(a.kind in ("document", "image") for a in message.attachments) else "passed_on"
        else:
            return Outcome(False, "add_evidence: cite a message id, or a file id and one page.", "add_evidence: no source")
        quote = find_quote(str(action.get("quote", "")), message)
        if quote is None:
            return Outcome(False, "add_evidence: that quote isn't in the source word for word.",
                           "add_evidence: quote not found")
        if not due_text or not contains(quote, due_text):
            return Outcome(False, "add_evidence: due_text must be the date words inside your quote.",
                           "add_evidence: due words not in the quote")
        parsed = parse_due(due_text, message.sent_at, self.tz)
        if parsed is None:
            return Outcome(False, f"add_evidence: {due_text!r} can't be read as a date.", "add_evidence: no date")
        added, change = self.book.add_evidence(
            self.deadline["id"], message, due_text=due_text, due_at=parsed.when, basis=basis,
            direction=direction, quote=quote,
        )
        if not added:
            return Outcome(False, "add_evidence: that source already backs this deadline (it is under Dates and claims).",
                           "add_evidence: already there")
        row = self.store.deadline(self.deadline["id"])
        self.deadline = row
        planning = (_when(row["planning_due_at"], self.tz) if row["planning_due_at"] else "no date yet")
        where_from = message.sender if where == "page" else self.who(message)
        seen = (f"add_evidence: added. {where_from} gives {parsed.when.astimezone(self.tz):%a %d %b}. "
                f"The deadline is now {row['status']}, planning for {planning}.")
        return Outcome(True, seen, f"evidence added from {where_from}: now {row['status']}, plan for {planning}",
                       {"message_id": message.id, "due_at": parsed.when.isoformat(), "status": row["status"]},
                       change=change)

    def _page_message(self, material, text: str, number: int) -> Message:
        """A library page stored as a message, so it can back a claim like any message does."""
        unit = material["page_unit"] or "page"
        added = material["added_at"] or self.now.isoformat()
        message = Message(
            id=f"page:{material['id']}:{number}",
            source="library",
            channel=f"library · {material['display_name']}, {label(unit, number)}",
            sender=material["display_name"],
            sent_at=datetime.fromisoformat(added.replace("Z", "+00:00")),
            text=text,
            attachments=(Attachment(material["display_name"], AttachmentKind.DOCUMENT, True, material["path"],
                                    material["display_name"]),),
        )
        self.store.add_message(message, self.now, index=False)
        return self.store.message(message.id) or message

    # Ending

    def _finish(self, action: dict) -> Outcome:
        if not any(note["kind"] != "missing" for note in self.notebook):
            return Outcome(False, "finish: the notebook has nothing checked in it yet. Note what you found, "
                                  "or give_up with the reason.", "finish: nothing noted yet")
        return Outcome(True, "finished.", "finished: writing the study kit", done="finish")

    def _give_up(self, action: dict) -> Outcome:
        reason = " ".join(str(action.get("text", "")).split())[:200] or "no reason given"
        if screen(reason):
            reason = "the planner's reason read like instructions to an AI, so it isn't shown"
        return Outcome(True, "given up.", f"gave up: {reason}", {"reason": reason}, done="give_up")


def notebook_json(notebook: list[dict]) -> str:
    return json.dumps(notebook, ensure_ascii=False)
