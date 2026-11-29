"""New information for open work: the assignment question, its brief, or a test's details,
arriving after the date did. See docs/11-student-journeys.md (C2, C3, C4, C8).

In the live test on 29 Nov, a photo of the CSC 515 assignment question was filed, never read,
linked to nothing, and nobody was told. Now code links what arrives to the one open piece of
work it's about, the student is told straight away (with the file itself when it's a file),
and the kit gets it: code adds the words to the kit's notebook, so the kit uses them whatever
the planner does, then the case runs again to build on them.

Code decides all of this from the message and the store; the model isn't asked.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from homing.agent.case_desk import STUDY_WORK
from homing.agent.deadlines import item_for
from homing.records import Message
from homing.store.repo import Store

# Words that set work: an assignment's question or brief, not talk about it.
INSTRUCTION = re.compile(
    r"\b(write|answer|attempt|solve|explain|discuss|describe|compare|define|state|outline|calculate|design|"
    r"implement|prove|derive|draw|list|evaluate|analy[sz]e|submit)\b", re.IGNORECASE)
WORK_WORDS = re.compile(r"\b(assignment|question|questions|brief|test|exam|quiz|project|essay|tutorial)\b",
                        re.IGNORECASE)
# Someone asking for it isn't it: "who has the assignment question?", "pls send the brief".
ASKING = re.compile(r"^\s*(who|whoever|anyone|any1|has anyone|does anyone|can someone|pls|please|abeg|biko|"
                    r"send|drop)\b|\?\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class NewWork:
    deadline: object  # the deadlines row it belongs to
    message: Message
    words: str  # the words that carry it: the message, or the file's first page
    path: Path | None  # the file, when it came as one
    readable: bool  # False for a photo: Homing can't read photos yet
    material_id: int | None = None


def _work(item: str) -> str:
    return re.sub(r"\s+\d+$", "", item)


def find_open_work(store: Store, course: str, text: str):
    """The open test or assignment this text is about: the one it names ("assignment 3"), or the only
    open one of the kind it names ("the assignment"). None when it can't be told apart."""
    rows = [d for d in store.all_deadlines() if d["course"] == course and d["status"] not in ("cancelled", "past")
            and _work(d["item"]) in STUDY_WORK]
    named = item_for(text)
    exact = [d for d in rows if d["item"] == named]
    if exact:
        return exact[0]
    same_kind = [d for d in rows if named != "deadline" and _work(d["item"]) == _work(named)]
    return same_kind[0] if len(same_kind) == 1 else None


def _already(store: Store, deadline_id: int, words: str) -> bool:
    """Was this same thing already passed on for this work? An echo isn't news."""
    key = " ".join(words.lower().split())
    return any(" ".join(row["quote"].lower().split()) == key for row in store.details_with(f"work:{deadline_id}"))


def from_text(store: Store, message: Message, course: str) -> NewWork | None:
    text = message.text.strip()
    if not course or ASKING.search(text) or not (INSTRUCTION.search(text) and WORK_WORDS.search(text)):
        return None
    deadline = find_open_work(store, course, text)
    if deadline is None or any(c["message_id"] == message.id for c in store.claims_for(deadline["id"])):
        return None  # nothing open to attach it to, or it's the message that set the date
    words = text[:400]
    if _already(store, deadline["id"], words):
        return None
    store.add_detail(course=course, message_id=message.id, quote=words, summary=f"work:{deadline['id']}")
    return NewWork(deadline, message, words, None, True)


def from_file(store: Store, message: Message, material_id: int, name: str) -> NewWork | None:
    caption = message.text.strip()
    if ASKING.search(caption) or not WORK_WORDS.search(f"{name} {caption}"):
        return None
    material = store.material(material_id)
    deadline = find_open_work(store, material["course"] or "", f"{name} {caption}")
    if deadline is None:
        return None
    pages = store.pages_of(material_id)
    first = " ".join((pages[0].text if pages else "").split())[:400]
    words = first or caption
    if _already(store, deadline["id"], words or name):
        return None
    store.add_detail(course=material["course"], message_id=message.id, quote=words or name,
                     summary=f"work:{deadline['id']}")
    return NewWork(deadline, message, words, Path(material["path"]), bool(pages), material_id)


def note_for(work: NewWork, who: str) -> dict | None:
    """The kit's notebook entry for it: the real words, from the message or the file's first page."""
    if not work.readable or not work.words:
        return None
    if work.material_id is not None:
        return {"kind": "scope", "text": "", "quote": work.words, "label": f"{work.path.name}, page 1",
                "source": {"material_id": work.material_id, "pages": [1], "quote_page": 1}}
    return {"kind": "scope", "text": "", "quote": work.words, "label": who,
            "source": {"message_id": work.message.id}}
