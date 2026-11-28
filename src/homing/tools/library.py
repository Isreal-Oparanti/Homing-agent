"""The library: every set of notes filed under its course, kept once, newest version on top.

See docs/03-agent-loop.md#tools-and-their-limits and docs/steps/15-reading.md. Files are
copied, hashed and read for their text (reading/pages.py), never run.

Checking a file against what you hold, in order:
1. the same bytes as a file already held: a repeat;
2. the same words as a file already held (a re-saved or re-exported copy): a repeat;
3. a version word in the name ("v2", "final"), or most pages word for word the same as
   a file in the course: a new version, with which pages changed;
4. otherwise: new.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from homing.audit.trace import Trace
from homing.clock import Clock
from homing.reading.compare import Changes, describe, page_changes, same_document
from homing.reading.pages import Reading, label, read_pages
from homing.store.repo import Store
from homing.verify.policy import GuardBlocked, require_inside

MAX_BYTES = 50 * 1024 * 1024
ALLOWED_SUFFIXES = {
    ".pdf", ".doc", ".docx", ".ppt", ".pptx", ".pps", ".ppsx", ".xls", ".xlsx", ".csv", ".txt",
    ".rtf", ".odt", ".odp", ".ods", ".epub", ".md", ".png", ".jpg", ".jpeg", ".webp",
}
UNSORTED = "Unsorted"
_COURSE = re.compile(r"(?<![A-Za-z])([A-Za-z]{3})[\s_\-]*(\d{3})(?!\d)")
# Words that mark a new version of the same document, not a different document.
_VERSION_WORDS = re.compile(
    r"\b(v\d+|ver(sion)?\s*\d*|final|corrected|updated|update|new|latest|copy|revised|edited)\b|\(\d+\)"
)


@dataclass(frozen=True)
class Filed:
    material_id: int
    course: str
    path: Path
    status: str  # "new", "new_version" or "repeat"
    replaces: str | None = None
    times_posted: int = 1
    reading: Reading | None = None
    changes: Changes | None = None
    matched_by: str = ""  # how a repeat or version was recognised: bytes, words, name or pages

    def summary(self) -> str:
        """One line for the trace and the terminal."""
        if self.status == "repeat":
            how = " (same words, different file)" if self.matched_by == "words" else ""
            return f"already in the library{how}, posted {self.times_posted} times"
        text = f"filed under {self.course}"
        if self.reading is not None:
            text += f", {read_summary(self.reading)}"
        if self.status == "new_version":
            text += f", a newer version of {self.replaces}"
            if self.changes is not None and self.reading is not None:
                text += f" ({describe(self.changes, self.reading.unit)})"
        return text


def read_summary(reading: Reading) -> str:
    """'24 slides read', 'not read: photos aren't read yet'."""
    if reading.status == "read":
        count = len(reading.pages)
        noun = label(reading.unit, list(range(1, count + 1))).split(" ")[0]
        flagged = f", {label(reading.unit, list(reading.flagged))} flagged" if reading.flagged else ""
        return f"{count} {noun} read{flagged}"
    return f"not read: {reading.reason}"


def course_from_name(name: str) -> str:
    """'CPE517 Module 1.pdf' -> 'CPE 517'; 'TPD_501_Note.pptx' -> 'TPD 501'; otherwise ''."""
    match = _COURSE.search(name)
    return f"{match[1].upper()} {match[2]}" if match else ""


def clean_name(name: str) -> str:
    """A safe file name: no folders, no odd characters, no leading dots, at most 120 characters."""
    base = Path(name.replace("\\", "/")).name
    stem, suffix = Path(base).stem, Path(base).suffix.lower()
    stem = re.sub(r"[^\w .()\-]", "_", stem).strip(" ._") or "file"
    stem = re.sub(r"\s+", " ", stem)[:120]
    return f"{stem}{suffix}"


def version_key(name: str) -> str:
    """Two names with the same key are versions of one document.

    'Notes v2 (final).pdf' and 'Notes.pdf' match; 'Module 1' and 'Module 2' don't,
    and nor do past questions from 2023 and 2024.
    """
    stem = Path(name).stem.lower().replace("_", " ").replace("-", " ")
    stem = _VERSION_WORDS.sub(" ", stem)
    stem = re.sub(r"[^\w\s]", " ", stem)  # brackets left behind by "(final)"
    return re.sub(r"\s+", " ", stem).strip()


def stage_attachment(location: str, staging: Path) -> Path:
    """A file an export included, as a path the library can file.

    A folder export gives a plain path. A zip export gives 'archive.zip::member': the member
    is copied out, capped at MAX_BYTES, under its own base name only (no '../' from the zip),
    into `staging`. Nothing is ever unpacked anywhere else.
    """
    if "::" not in location:
        return Path(location)
    archive_path, member = location.split("::", 1)
    target = staging / clean_name(Path(member.replace("\\", "/")).name)
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_path) as archive, archive.open(member) as handle:
        data = handle.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise GuardBlocked(f"Refused {target.name}: over the 50 MB limit.")
    target.write_bytes(data)
    return target


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Library:
    def __init__(self, root: Path, store: Store, trace: Trace | None, clock: Clock | None = None) -> None:
        self.root = root
        self.store = store
        self.trace = trace
        self.clock = clock  # the agent's clock, so a replayed file arrives at its replayed time

    def _emit(self, type_: str, summary: str, *, tool: str = "library.file", **detail: object) -> None:
        if self.trace is not None:
            self.trace.emit(type_, summary, tool=tool, **detail)

    def notes_path(self, row) -> Path:
        path = Path(row["path"])
        return require_inside(path.with_name(path.name + ".notes.md"), self.root)

    def changes_text(self, row) -> str:
        """'A newer version of "Week 6.pdf": slides 7 and 9 changed.' or ''."""
        if row["replaces_id"] is None:
            return ""
        older = self.store.material(row["replaces_id"])
        changes = Changes.from_dict(json.loads(row["changes"])) if row["changes"] else None
        what = describe(changes, row["page_unit"] or "page") if changes else "not compared (one of them couldn't be read)"
        return f'A newer version of "{older["display_name"] if older else "an older file"}": {what}.'

    async def take_notes(self, material_id: int, gateway, model: str):
        """Notes on one read file: the model proposes, reading/notes.py keeps what's in the file,
        and the notes are saved and filed next to it as <file>.notes.md."""
        from homing.llm.gateway import BudgetExceeded, ModelError
        from homing.reading.notes import markdown, write_notes

        row = self.store.material(material_id)
        if row is None or row["read_status"] != "read":
            return None
        flagged = json.loads(row["flagged_pages"] or "[]")
        self._emit("tool_call", f"notes for {row['display_name']}", tool="library.notes", material_id=material_id,
                   pages=row["page_count"], left_out=flagged)
        try:
            notes = await write_notes(
                gateway, self.store.pages_of(material_id), row["page_unit"] or "page", model=model,
                flagged=flagged, name=row["display_name"], course=row["course"],
            )
        except BudgetExceeded:
            raise
        except ModelError as error:
            self._emit("tool_error", f"notes for {row['display_name']} failed: {error}", tool="library.notes",
                       material_id=material_id)
            return None
        now = self.clock.now() if self.clock else datetime.now(UTC)
        self.store.save_notes(material_id, model=model, notes=notes.as_dict(), dropped=notes.dropped,
                              pages_read=notes.pages_read, written_at=now)
        path = self.notes_path(row)
        path.write_text(markdown(row, {**notes.as_dict(), "dropped": notes.dropped}, self.changes_text(row), now),
                        encoding="utf-8")
        self._emit(
            "tool_result",
            f"notes: {len(notes.topics)} topics, {len(notes.key_terms)} key terms, {len(notes.stressed)} marked "
            f"important; {len(notes.dropped)} thrown away by the checks",
            tool="library.notes",
            material_id=material_id,
            kind=notes.kind,
            topics=[topic["name"] for topic in notes.topics],
            dropped=notes.dropped,
            left_out=notes.left_out,
            path=str(path),
        )
        return notes

    def file(
        self,
        source: Path,
        *,
        display_name: str | None = None,
        course: str = "",
        message_id: str | None = None,
    ) -> Filed:
        name = display_name or source.name
        self._emit("tool_call", f"file {name}", name=name, course=course or None, message_id=message_id)
        try:
            filed = self._file(source, name, course, message_id)
        except GuardBlocked as blocked:
            self._emit("guard_blocked", blocked.reason, name=name)
            raise
        reading = filed.reading
        self._emit(
            "tool_result",
            filed.summary(),
            name=name,
            course=filed.course,
            status=filed.status,
            material_id=filed.material_id,
            path=str(filed.path),
            matched_by=filed.matched_by or None,
            read_status=reading.status if reading else None,
            pages=len(reading.pages) if reading else None,
            flagged_pages=list(reading.flagged) if reading else None,
            changes=filed.changes.as_dict() if filed.changes else None,
        )
        return filed

    def read_existing(self, row) -> Filed:
        """Read a file filed before reading existed (`homing library read`). Older versions go first."""
        path = Path(row["path"])
        self._emit("tool_call", f"read {row['display_name']}", name=row["display_name"], material_id=row["id"])
        require_inside(path, self.root)
        reading = read_pages(path, row["display_name"])
        self._save_reading(row["id"], reading)
        changes = None
        if row["replaces_id"] is not None and reading.pages:
            older_pages = self.store.pages_of(row["replaces_id"])
            if older_pages:
                changes = page_changes(older_pages, reading.pages)
                self.store.set_changes(row["id"], changes.as_dict())
        older = self.store.material(row["replaces_id"]) if row["replaces_id"] is not None else None
        filed = Filed(
            row["id"], row["course"], path, "new_version" if older else "new",
            older["display_name"] if older else None, row["times_posted"], reading, changes,
        )
        self._emit("tool_result", filed.summary(), name=row["display_name"], material_id=row["id"],
                   read_status=reading.status, pages=len(reading.pages), flagged_pages=list(reading.flagged),
                   changes=changes.as_dict() if changes else None)
        return filed

    def _save_reading(self, material_id: int, reading: Reading) -> None:
        self.store.save_reading(
            material_id,
            status=reading.status,
            reason=reading.reason,
            unit=reading.unit,
            pages=reading.pages,
            text_sha=reading.text_sha,
            flags=reading.flags,
            flagged=reading.flagged,
        )

    def _file(self, source: Path, name: str, course: str, message_id: str | None) -> Filed:
        suffix = Path(name).suffix.lower() or source.suffix.lower()
        if suffix not in ALLOWED_SUFFIXES:
            raise GuardBlocked(f"Refused {name}: {suffix or 'no extension'} isn't a study material type.")
        size = source.stat().st_size
        if size > MAX_BYTES:
            raise GuardBlocked(f"Refused {name}: {size // (1024 * 1024)} MB is over the 50 MB limit.")

        digest = sha256_of(source)
        existing = self.store.material_by_sha(digest)
        if existing is not None:
            times = self.store.material_posted_again(existing["id"])
            return Filed(existing["id"], existing["course"], Path(existing["path"]), "repeat", None, times,
                         matched_by="bytes")

        # Read before deciding: a re-saved copy has new bytes but the same words.
        reading = read_pages(source, name)
        same_words = self.store.material_by_text_sha(reading.text_sha) if reading.text_sha else None
        if same_words is not None:
            times = self.store.material_posted_again(same_words["id"])
            return Filed(same_words["id"], same_words["course"], Path(same_words["path"]), "repeat", None, times,
                         reading=reading, matched_by="words")

        course = course or course_from_name(name) or UNSORTED
        folder = self.root / course
        cleaned = clean_name(name if Path(name).suffix else name + suffix)
        destination = require_inside(folder / cleaned, self.root)
        counter = 2
        while destination.exists():
            destination = require_inside(folder / f"{Path(cleaned).stem} ({counter}){Path(cleaned).suffix}", self.root)
            counter += 1

        older, matched_by = None, ""
        key = version_key(cleaned)
        current = [row for row in self.store.materials_in_course(course) if row["replaced_by"] is None]
        for row in current:
            if version_key(row["display_name"]) == key:
                older, matched_by = row, "name"
        if older is None and reading.pages:
            # The same document under an unrelated name: most of its pages word for word.
            for row in current:
                if row["read_status"] == "read" and same_document(self.store.pages_of(row["id"]), reading.pages):
                    older, matched_by = row, "pages"
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        material_id = self.store.add_material(
            course=course,
            sha256=digest,
            display_name=cleaned,
            path=str(destination),
            first_message_id=message_id,
            replaces_id=older["id"] if older else None,
            added_at=self.clock.now() if self.clock else None,
        )
        self._save_reading(material_id, reading)
        if older is not None:
            changes = None
            older_pages = self.store.pages_of(older["id"])
            if older_pages and reading.pages:
                changes = page_changes(older_pages, reading.pages)
                self.store.set_changes(material_id, changes.as_dict())
            return Filed(material_id, course, destination, "new_version", older["display_name"],
                         reading=reading, changes=changes, matched_by=matched_by)
        return Filed(material_id, course, destination, "new", reading=reading)
