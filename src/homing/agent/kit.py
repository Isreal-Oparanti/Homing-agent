"""The study kit: written by code from a case's checked notebook, never by the model.

Every line in it is either a fact from the deadline (its date and status, from the
evidence rules) or a note whose quote code found word for word in a message or a page.
It's filed in the library as Markdown, and as a PDF that opens on any phone.
See docs/steps/16-cases.md#part-4-the-study-kit.
"""

from __future__ import annotations

import re
from datetime import datetime, tzinfo
from pathlib import Path

from homing.agent.messages import title, when
from homing.reading.pdf_writer import paginate, write_pdf
from homing.tools.library import clean_name
from homing.verify.policy import require_inside

SECTIONS = [
    ("venue", "Where"),
    ("scope", "What's on it"),
    ("format", "Format"),
    ("read", "Read these"),
    ("hint", "What the lecturer stressed"),
    ("past_question", "Past questions that match"),
]


def _due(deadline, tz: tzinfo, now: datetime) -> tuple[str, bool]:
    if not deadline["planning_due_at"]:
        return "no date yet", False
    moment = datetime.fromisoformat(deadline["planning_due_at"].replace("Z", "+00:00"))
    return when(moment, tz, now), deadline["status"] == "settled"


def kit_markdown(case_id: int, deadline, notebook: list[dict], steps: int, tz: tzinfo, now: datetime,
                 runs: int = 1) -> str:
    name = title(deadline["course"], deadline["item"])
    due, settled = _due(deadline, tz, now)
    if deadline["status"] == "cancelled":
        when_line = f"**When:** cancelled (it was {due}). This kit is kept in case it comes back."
    elif not deadline["planning_due_at"]:
        when_line = "**When:** no date yet. This kit will be updated when one is given."
    elif settled:
        when_line = f"**When:** {due}. Settled."
    else:
        when_line = f"**When:** {due}. Not settled yet: plan for this date, because early costs nothing."
    lines = [f"# {name}: your study kit", "", when_line, ""]
    for kind, heading in SECTIONS:
        notes = [note for note in notebook if note["kind"] == kind]
        if not notes:
            continue
        lines += [f"## {heading}", ""]
        for note in notes:
            if kind == "read":
                lines.append(f"- **{note['text']}**: {note['label']}")
                lines.append(f"  > {note['quote']}")
            else:
                # Only the quote and its source: the planner's own paraphrase stays in the case file.
                lines.append(f"- \"{note['quote']}\" ({note['label']})")
        lines.append("")
    elsewhere = [note for note in notebook if note["kind"] == "file_elsewhere"]
    missing = [note for note in notebook if note["kind"] == "missing"]
    if elsewhere or missing:
        lines += ["## Not in your library yet", ""]
        for note in elsewhere:
            # No promise the code doesn't keep: files sent to the bot privately aren't read, so don't say "forward it".
            lines.append(f"- **{note['text']}**, shared by {note['label']}. I don't have the file itself, so ask "
                         "them for it.")
        for note in missing:
            lines.append(f"- {note['text']} (I searched every group and every file)")
        lines.append("")
    over = f" over {runs} runs" if runs > 1 else ""
    lines += [
        "---",
        f"Put together by Homing on {now.astimezone(tz):%a %d %b %Y} in {steps} steps{over}. Every quote above "
        "was checked word for word against the message or page it came from"
        + (", except the words marked \"read from the photo\": those are the model's reading of a photo, which code "
           "can't check, so look at the photo itself. " if any("read from the photo" in str(n.get("label", ""))
                                                               for n in notebook) else ". ")
        + ("The lines under \"Not in your library yet\" are what Homing searched for and didn't find. "
           if elsewhere or missing else "")
        + f"How it was found: `homing case show {case_id}`.",
    ]
    return "\n".join(lines)


def plain(markdown: str) -> str:
    """The kit as plain text, for the PDF."""
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", markdown)
    text = re.sub(r"`(.+?)`", r"\1", text)
    text = re.sub(r"^#+ ", "", text, flags=re.MULTILINE)
    text = text.replace("\n  > ", "\n    ").replace("---", "")
    return text


def write_kit(library_root: Path, case_id: int, deadline, notebook: list[dict], steps: int, tz: tzinfo,
              now: datetime, runs: int = 1) -> tuple[Path, Path]:
    """Write the kit into library/<course>/kits/, as .md and .pdf. Returns both paths."""
    markdown = kit_markdown(case_id, deadline, notebook, steps, tz, now, runs)
    stem = clean_name(f"{title(deadline['course'], deadline['item'])} kit.md")
    md_path = require_inside(library_root / deadline["course"] / "kits" / stem, library_root)
    pdf_path = require_inside(md_path.with_suffix(".pdf"), library_root)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(markdown, encoding="utf-8")
    write_pdf(pdf_path, paginate(plain(markdown)))
    return md_path, pdf_path


def counts(notebook: list[dict]) -> dict:
    """What the student's message sums up: how many of each kind of note."""
    reads = [note for note in notebook if note["kind"] == "read"]
    pages = sum(len(note["source"]["pages"]) for note in reads if note.get("source"))
    files = len({note["source"]["material_id"] for note in reads if note.get("source")})
    first_scope = next((note["quote"] for note in notebook if note["kind"] == "scope"), "")
    missing = [note["text"] for note in notebook if note["kind"] in ("missing", "file_elsewhere")]
    return {
        "scope": first_scope,
        "files": files,
        "pages": pages,
        "hints": sum(1 for note in notebook if note["kind"] == "hint"),
        "past_questions": sum(1 for note in notebook if note["kind"] == "past_question"),
        "missing": missing,
    }
