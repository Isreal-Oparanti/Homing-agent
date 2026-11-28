"""Checking a file against what you hold: a repeat, a newer version, or something new.

Pages are compared by their text, not their bytes, so a re-saved PDF with the same
words is a repeat, and a new version says which pages changed. See
docs/steps/15-reading.md#part-2-checking-against-what-you-hold.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from homing.reading.pages import Page, fingerprint_text, label

SAME_DOCUMENT_SHARE = 0.6  # this share of pages identical makes two files versions of one document
SAME_DOCUMENT_MIN_PAGES = 2


@dataclass(frozen=True)
class Changes:
    added: list[int] = field(default_factory=list)  # numbered as in the new version
    changed: list[int] = field(default_factory=list)  # numbered as in the new version
    removed: list[int] = field(default_factory=list)  # numbered as in the old version
    same: int = 0

    def as_dict(self) -> dict:
        return {"added": self.added, "changed": self.changed, "removed": self.removed, "same": self.same}

    @classmethod
    def from_dict(cls, data: dict | None) -> Changes | None:
        if not data:
            return None
        return cls(list(data.get("added", [])), list(data.get("changed", [])), list(data.get("removed", [])),
                   int(data.get("same", 0)))

    @property
    def nothing(self) -> bool:
        return not (self.added or self.changed or self.removed)


def _prints(pages: list[Page] | tuple[Page, ...]) -> list[str]:
    return [hashlib.sha1(fingerprint_text(page.text).encode("utf-8")).hexdigest() for page in pages]


def page_changes(old: list[Page] | tuple[Page, ...], new: list[Page] | tuple[Page, ...]) -> Changes:
    """Which pages of the new version are new, changed or gone, against the old one."""
    a, b = _prints(old), _prints(new)
    matcher = SequenceMatcher(None, a, b, autojunk=False)
    added, changed, removed, same = [], [], [], 0
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            same += i2 - i1
        elif tag == "insert":
            added += [new[j].number for j in range(j1, j2)]
        elif tag == "delete":
            removed += [old[i].number for i in range(i1, i2)]
        else:  # replace: pair pages up, then whatever is left over was added or removed
            pairs = min(i2 - i1, j2 - j1)
            changed += [new[j1 + k].number for k in range(pairs)]
            added += [new[j].number for j in range(j1 + pairs, j2)]
            removed += [old[i].number for i in range(i1 + pairs, i2)]
    return Changes(added, changed, removed, same)


def share_identical(old: list[Page] | tuple[Page, ...], new: list[Page] | tuple[Page, ...]) -> tuple[float, int]:
    """(share of pages identical, number identical), against the longer of the two."""
    if not old or not new:
        return 0.0, 0
    a, b = _prints(old), _prints(new)
    same = sum(block.size for block in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks())
    return same / max(len(a), len(b)), same


def same_document(old: list[Page] | tuple[Page, ...], new: list[Page] | tuple[Page, ...]) -> bool:
    """Versions of one document, even under unrelated names: most pages are word for word the same.

    Narrow on purpose (see step 06): two different documents wrongly joined would hide
    one of them, so it takes at least two identical pages and 60% of the longer file.
    """
    share, same = share_identical(old, new)
    return same >= SAME_DOCUMENT_MIN_PAGES and share >= SAME_DOCUMENT_SHARE


def describe(changes: Changes, unit: str) -> str:
    """'slides 7 and 9 changed, slide 15 added'. Plain words for the student."""
    parts = []
    if changes.changed:
        parts.append(f"{label(unit, changes.changed)} changed")
    if changes.added:
        parts.append(f"{label(unit, changes.added)} added")
    if changes.removed:
        parts.append(f"{label(unit, changes.removed)} taken out")
    return ", ".join(parts) if parts else "same words, new file"
