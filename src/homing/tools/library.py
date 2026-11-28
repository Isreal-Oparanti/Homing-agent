"""The library: every set of notes filed under its course, kept once, newest version on top.

See docs/03-agent-loop.md#tools-and-their-limits. Files are copied and hashed, never opened or run.
"""

from __future__ import annotations

import hashlib
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from homing.audit.trace import Trace
from homing.clock import Clock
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

    def _emit(self, type_: str, summary: str, **detail: object) -> None:
        if self.trace is not None:
            self.trace.emit(type_, summary, tool="library.file", **detail)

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
        summary = {
            "new": f"filed under {filed.course}",
            "new_version": f"filed under {filed.course}, replacing {filed.replaces}",
            "repeat": f"already in the library (posted {filed.times_posted} times)",
        }[filed.status]
        self._emit(
            "tool_result",
            summary,
            name=name,
            course=filed.course,
            status=filed.status,
            material_id=filed.material_id,
            path=str(filed.path),
        )
        return filed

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
            return Filed(existing["id"], existing["course"], Path(existing["path"]), "repeat", None, times)

        course = course or course_from_name(name) or UNSORTED
        folder = self.root / course
        cleaned = clean_name(name if Path(name).suffix else name + suffix)
        destination = require_inside(folder / cleaned, self.root)
        counter = 2
        while destination.exists():
            destination = require_inside(folder / f"{Path(cleaned).stem} ({counter}){Path(cleaned).suffix}", self.root)
            counter += 1

        older = None
        key = version_key(cleaned)
        for row in self.store.materials_in_course(course):
            if version_key(row["display_name"]) == key and row["replaced_by"] is None:
                older = row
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
        if older is not None:
            return Filed(material_id, course, destination, "new_version", older["display_name"])
        return Filed(material_id, course, destination, "new")
