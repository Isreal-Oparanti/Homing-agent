"""Notes on a study file: the model proposes them, code keeps only what's really in the file.

See docs/steps/15-reading.md#part-3-notes-checked-against-the-file. Checks, per item:
- a topic is kept only if its quote is found word for word on one of the pages it cites,
  and most of its name's words are on those pages too;
- a key term is kept only if it appears in the file;
- a "stressed" line is kept only if its quote is on the page it cites.
Everything thrown away is recorded with the reason. There's no free-text summary: the
one-line description is built by code from the checked topics, so a hostile file has
no field to write its own words into. Pages flagged as text aimed at an AI are never
sent to the model.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from homing.llm.gateway import Gateway
from homing.llm.schemas import NOTES_SCHEMA
from homing.privacy import Masker
from homing.reading.pages import Page, label
from homing.verify.quotes import contains, find_in_text

PROMPT = (Path(__file__).resolve().parent.parent / "llm" / "prompts" / "notes.md").read_text(encoding="utf-8")
CHUNK_PAGES = 40
MAX_CHUNKS = 3
MAX_CHARS_PER_CALL = 40_000
MIN_CHARS_PER_PAGE, MAX_CHARS_PER_PAGE = 600, 2500
MAX_TOPICS, MAX_TERMS, MAX_STRESSED = 15, 25, 8
_NAME_STOPWORDS = frozenset("introduction overview basics part section chapter about their with from into using".split())


@dataclass
class Notes:
    kind: str = "other"
    topics: list[dict] = field(default_factory=list)  # name, pages, quote, quote_page
    key_terms: list[str] = field(default_factory=list)
    stressed: list[dict] = field(default_factory=list)  # page, quote
    dropped: list[dict] = field(default_factory=list)  # what, item, why
    pages_read: list[int] = field(default_factory=list)
    left_out: list[int] = field(default_factory=list)  # flagged pages, never sent

    def as_dict(self) -> dict:
        return {"kind": self.kind, "topics": self.topics, "key_terms": self.key_terms, "stressed": self.stressed,
                "left_out": self.left_out}


def plan_calls(pages: list[Page], flagged: list[int]) -> tuple[list[list[Page]], list[int]]:
    """Which pages go to the model, in calls of up to CHUNK_PAGES. Flagged pages stay out."""
    sendable = [page for page in pages if page.number not in set(flagged)]
    left_out = [page.number for page in pages if page.number in set(flagged)]
    chunks = [sendable[i : i + CHUNK_PAGES] for i in range(0, len(sendable), CHUNK_PAGES)]
    return chunks[:MAX_CHUNKS], left_out


def render(chunk: list[Page], unit: str) -> str:
    budget = max(MIN_CHARS_PER_PAGE, min(MAX_CHARS_PER_PAGE, MAX_CHARS_PER_CALL // max(1, len(chunk))))
    blocks = []
    for page in chunk:
        text = page.text if len(page.text) <= budget else page.text[:budget] + "\n[…the rest of this one is cut]"
        blocks.append(f'<{unit} n="{page.number}">\n{text}\n</{unit}>')
    return "\n".join(blocks)


def _fold(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold()


def _name_on_pages(name: str, text: str) -> bool:
    """Most of the topic name's real words are on its pages (first five letters, so 'schedule' finds 'scheduling')."""
    folded = _fold(text)
    words = [w for w in re.findall(r"[^\W\d_][\w'-]{3,}", _fold(name)) if w not in _NAME_STOPWORDS]
    if not words:
        return _fold(name).strip() in folded
    hits = sum(1 for word in words if word[:5] in folded)
    return hits * 2 >= len(words)


def check(answers: list[dict], pages: dict[int, Page]) -> Notes:
    """Keep only what's in the file. `answers` is one model answer per call."""
    notes = Notes(pages_read=sorted(pages))
    kinds = Counter(answer.get("kind", "other") for answer in answers)
    notes.kind = kinds.most_common(1)[0][0] if kinds else "other"
    whole = "\n".join(page.text for page in pages.values())

    def drop(what: str, item: str, why: str) -> None:
        notes.dropped.append({"what": what, "item": item[:160], "why": why})

    seen_names: set[str] = set()
    for answer in answers:
        for topic in answer.get("topics", []):
            name = re.sub(r"\s+", " ", str(topic.get("name", ""))).strip()[:80]
            cited = sorted({n for n in topic.get("pages", []) if isinstance(n, int) and n in pages})
            if not name:
                continue
            if name.casefold() in seen_names:
                continue
            if not cited:
                drop("topic", name, "its pages aren't in the file")
                continue
            quote, quote_page = None, None
            for number in cited:
                quote = find_in_text(str(topic.get("quote", "")), pages[number].text)
                if quote:
                    quote_page = number
                    break
            if quote is None:
                drop("topic", name, "its quote isn't on its pages word for word")
                continue
            if not _name_on_pages(name, "\n".join(pages[n].text for n in cited)):
                drop("topic", name, "its name isn't on its pages")
                continue
            if len(notes.topics) >= MAX_TOPICS:
                drop("topic", name, f"more than {MAX_TOPICS} topics")
                continue
            seen_names.add(name.casefold())
            notes.topics.append({"name": name, "pages": cited, "quote": quote, "quote_page": quote_page})

        for term in answer.get("key_terms", []):
            term = re.sub(r"\s+", " ", str(term)).strip()
            if not term or len(term) > 60 or term.casefold() in {t.casefold() for t in notes.key_terms}:
                continue
            if not contains(whole, term):
                drop("key term", term, "it isn't in the file")
            elif len(notes.key_terms) < MAX_TERMS:
                notes.key_terms.append(term)

        for line in answer.get("stressed", []):
            number = line.get("page")
            if number not in pages:
                drop("stressed", str(line.get("quote", "")), "its page isn't in the file")
                continue
            quote = find_in_text(str(line.get("quote", "")), pages[number].text)
            if quote is None:
                drop("stressed", str(line.get("quote", "")), "its quote isn't on its page word for word")
            elif len(notes.stressed) < MAX_STRESSED and quote not in {s["quote"] for s in notes.stressed}:
                notes.stressed.append({"page": number, "quote": quote})
    return notes


async def write_notes(
    gateway: Gateway,
    pages: list[Page],
    unit: str,
    *,
    model: str,
    flagged: list[int],
    name: str,
    course: str,
) -> Notes:
    """One model call per CHUNK_PAGES pages (at most MAX_CHUNKS), then the checks."""
    chunks, left_out = plan_calls(pages, flagged)
    answers = []
    for chunk in chunks:
        answer = await gateway.complete(
            purpose="notes",
            model=model,
            messages=[
                {"role": "system", "content": PROMPT},
                {"role": "user", "content": f"File: {name}\nCourse: {course}\n\n{render(chunk, unit)}"},
            ],
            schema=NOTES_SCHEMA,
            schema_name="file_notes",
            masker=Masker(name_runs=False),
            max_tokens=12000,
        )
        answers.append(answer.data)
    sent = {page.number: page for chunk in chunks for page in chunk}
    notes = check(answers, sent)
    notes.left_out = left_out
    return notes


def one_line(notes: dict | None, unit: str, count: int) -> str:
    """'24 slides on process scheduling, round robin and deadlock', built from checked topics only."""
    noun = label(unit, list(range(1, count + 1))).split(" ")[0] if count else unit + "s"
    if not notes or not notes.get("topics"):
        return f"{count} {noun}"
    names = [topic["name"] for topic in notes["topics"][:3]]
    joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return f"{count} {noun} on {joined}"


def markdown(row, notes: dict, changes_text: str, written_at: datetime) -> str:
    """The notes file filed next to the material: library/<course>/<file>.notes.md."""
    unit = row["page_unit"] or "page"
    lines = [
        f"# {row['display_name']}",
        "",
        f"{row['course']} · {one_line(notes, unit, row['page_count'] or 0)}",
        f"Notes written {written_at:%a %d %b %Y}. Every quote and term below was checked against the file's text.",
        "",
    ]
    if notes.get("topics"):
        lines += ["## What it covers", ""]
        for topic in notes["topics"]:
            lines.append(f"- **{topic['name']}** ({label(unit, topic['pages'])})")
            lines.append(f"  > {topic['quote']} ({label(unit, topic['quote_page'])})")
        lines.append("")
    if notes.get("key_terms"):
        lines += ["## Key terms", "", " · ".join(notes["key_terms"]), ""]
    if notes.get("stressed"):
        lines += ["## Marked as important", ""]
        lines += [f"- > {line['quote']} ({label(unit, line['page'])})" for line in notes["stressed"]]
        lines.append("")
    if changes_text:
        lines += ["## Changes from the last version", "", changes_text, ""]
    left_out = notes.get("left_out") or []
    dropped = notes.get("dropped") or []
    if left_out or dropped:
        lines += ["## Left out", ""]
        if left_out:
            lines.append(f"- {label(unit, left_out).capitalize()}: text aimed at an AI, so never sent to the model.")
        if dropped:
            lines.append(f"- {len(dropped)} note(s) thrown away because they weren't in the file word for word.")
        lines.append("")
    return "\n".join(lines)
