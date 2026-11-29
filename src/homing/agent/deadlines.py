"""The deadline book: checked labels become claims, claims become deadlines.

Which deadline a claim is about is worked out by code: the course plus the kind of
work and its number ("CSC 505 assignment 2"). The status comes from the evidence
rules (verify/evidence.py), never from the model. See docs/03-agent-loop.md#deadlines.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, tzinfo

from homing.audit.trace import Trace
from homing.clock import Clock
from homing.records import Message, Sorting
from homing.store.repo import Store
from homing.tools.calendar import Calendar
from homing.verify.evidence import CANCELS, LECTURER_SAID, OFFICIAL_RELAY, Decision, Evidence, decide
from homing.verify.labels import CheckedSorting
from homing.verify.people import People

GENERAL = "General"
JOIN_WINDOW = timedelta(days=10)  # (confirm on more real data)
_WORK = [
    "lab report", "practical report", "siwes report", "term paper", "past question",
    "assignment", "essay", "test", "exam", "quiz", "project", "presentation", "practical", "report",
    "seminar", "tutorial", "form", "registration", "payment", "logbook", "orientation", "defence",
    "defense", "ca",
]
_WORK_RE = re.compile(r"\b(" + "|".join(re.escape(w) for w in _WORK) + r")s?\b(?:\s*(?:no\.?\s*)?(\d{1,2})\b)?", re.IGNORECASE)


def item_for(text: str) -> str:
    """'CSC 505 assignment 2 is due…' -> 'assignment 2'; nothing recognisable -> 'deadline'."""
    match = _WORK_RE.search(text)
    if not match:
        return "deadline"
    work = match[1].lower()
    work = {"defense": "defence", "ca": "test"}.get(work, work)
    return f"{work} {match[2]}" if match[2] else work


@dataclass(frozen=True)
class Change:
    deadline_id: int
    course: str
    item: str
    before: str
    decision: Decision
    before_planning: str | None = None
    confirmed: bool = False  # same date as before, now backed by a rep or the official group for the first time
    rumour: str = ""  # "cancelled": someone unbacked says it's cancelled; the date stands


class DeadlineBook:
    def __init__(
        self,
        store: Store,
        trace: Trace | None,
        clock: Clock,
        calendar: Calendar | None,
        tz: tzinfo = UTC,
    ) -> None:
        self.store = store
        self.trace = trace
        self.clock = clock
        self.calendar = calendar
        self.tz = tz

    def _emit(self, type_: str, summary: str, **detail: object) -> None:
        if self.trace is not None:
            self.trace.emit(type_, summary, **detail)

    def consider(self, message: Message, sorting: Sorting, checked: CheckedSorting) -> Change | None:
        """Add a checked deadline or change label as a claim, and recompute its deadline."""
        if not checked.verified or sorting.kind not in ("deadline", "change"):
            return None
        course = checked.course or GENERAL
        item = item_for(f"{checked.quote}\n{message.text}")
        row = None
        if course == GENERAL and item == "deadline":
            # "The portal actually closes Monday": no course, no kind of work. It continues
            # whatever deadline this group was just discussing, if any.
            row = self._open(self.store.deadlines_in_channel(message.channel), message)
            if row is None:
                self._emit("claim_unmatched", "a deadline or change with no course and no kind of work", message_id=message.id)
                return None
            course, item = row["course"], row["item"]
        if row is None and course == GENERAL:
            # A reply rarely repeats the course: "he said Friday for assignment 2".
            # Attach it to the same work discussed in this group recently.
            row = self._open(self.store.deadlines_for(GENERAL, item, channel=message.channel), message)
            if row is not None:
                course = row["course"]
        if row is None and course != GENERAL and not re.search(r"\d", item):
            # "The CSC 515 assignment question" when Assignment 3 is the only CSC 515 assignment open:
            # it's about that one, not a new, undated "CSC 515 assignment" (live test, 29 Nov).
            row = open_numbered(self.store, course, item)
            if row is not None:
                item = row["item"]
        row = row or self._open(self.store.deadlines_for(course, item), message)
        deadline_id = row["id"] if row else self.store.create_deadline(course, item, self.clock.now())
        claim_id = self.store.add_claim(
            deadline_id=deadline_id,
            message_id=message.id,
            due_text=sorting.due_text,
            due_at=checked.due_at,
            basis=sorting.basis,
            direction=sorting.direction,
            quote=checked.quote,
        )
        if claim_id is None:
            return None
        self._emit(
            "tool_call",
            f"add a claim to {course} {item}",
            tool="deadlines.add_claim",
            deadline_id=deadline_id,
            message_id=message.id,
            due_at=checked.due_at.isoformat() if checked.due_at else None,
        )
        return self.recompute(deadline_id)

    def add_evidence(
        self,
        deadline_id: int,
        message: Message,
        *,
        due_text: str,
        due_at: datetime | None,
        basis: str,
        direction: str,
        quote: str,
    ) -> tuple[bool, Change | None]:
        """A case found evidence for its own deadline: a page of a file, or a message the sorter
        missed. It becomes an ordinary claim, and the same evidence rules decide the status.
        Returns (added, change); added is False when this source already backs the deadline."""
        claim_id = self.store.add_claim(
            deadline_id=deadline_id, message_id=message.id, due_text=due_text, due_at=due_at,
            basis=basis, direction=direction, quote=quote,
        )
        if claim_id is None:
            return False, None
        self._emit("tool_call", f"add case evidence to deadline {deadline_id}", tool="deadlines.add_claim",
                   deadline_id=deadline_id, message_id=message.id, due_at=due_at.isoformat() if due_at else None)
        return True, self.recompute(deadline_id)

    @staticmethod
    def _open(candidates: list, message: Message):
        """The deadline this message continues, if any.

        Same kind of work isn't enough: "submit your logbook" in October and "collect your
        logbook" in November are different tasks. A message joins a deadline only if that
        deadline was discussed in the last JOIN_WINDOW and its date hadn't passed yet.
        """
        for row in candidates:
            last = datetime.fromisoformat(row["last_claim_at"].replace("Z", "+00:00"))
            if message.sent_at - last > JOIN_WINDOW:
                continue
            if row["planning_due_at"]:
                due = datetime.fromisoformat(row["planning_due_at"].replace("Z", "+00:00"))
                if message.sent_at > due + timedelta(hours=12):
                    continue
            return row
        return None

    def recompute(self, deadline_id: int) -> Change | None:
        deadline = self.store.deadline(deadline_id)
        rows = self.store.claims_for(deadline_id)
        officials = set(self.store.get_profile("official_channels", []))
        people = People.of(self.store.get_profile("reps", []), self.store.get_profile("trusted", []))
        evidence = []
        for row in rows:
            attachments = json.loads(row["attachments"])
            evidence.append(
                Evidence(
                    claim_id=row["id"],
                    sender=row["sender"],
                    sent_at=datetime.fromisoformat(row["sent_at"].replace("Z", "+00:00")),
                    due_at=datetime.fromisoformat(row["due_at"].replace("Z", "+00:00")) if row["due_at"] else None,
                    basis=row["basis"],
                    cancels=row["direction"] == "less_work" and bool(CANCELS.search(row["quote"])) and not row["due_at"],
                    from_official=row["channel"] in officials or people.is_rep(row["sender"]),
                    relayed_official=bool(OFFICIAL_RELAY.search(row["text"])),
                    lecturer_quoted=bool(LECTURER_SAID.search(row["text"])),
                    has_document=any(a.get("kind") in ("document", "image") for a in attachments),
                    trusted=people.is_trusted(row["sender"]) and row["channel"] not in officials,
                )
            )
        decision = decide(evidence, self.clock.now())
        for claim_id, weight in decision.weights.items():
            self.store.set_claim_weight(claim_id, weight)

        before = deadline["status"]
        before_planning = deadline["planning_due_at"]
        self.store.update_deadline(
            deadline_id,
            status=decision.status,
            planning_due_at=decision.planning_due_at,
            settled_due_at=decision.settled_due_at,
            updated_at=self.clock.now(),
        )
        planning = decision.planning_due_at
        new_planning = self.store.deadline(deadline_id)["planning_due_at"]
        changed = before != decision.status or before_planning != new_planning
        when = f"{planning.astimezone(self.tz):%a %d %b %H:%M}" if planning else "no date yet"
        if not changed:
            if _newly_confirmed(evidence, decision):
                summary, why, flags = "confirmed by a rep or the official group", \
                    "A rep or the official group now says the same date.", {"confirmed": True}
            elif _cancel_rumour(evidence, decision):
                # The date stands (a lone, unbacked "it's cancelled" can't move it), but saying nothing
                # would leave the student hearing it from the group instead, unchecked (A9).
                summary, why, flags = "someone says it's cancelled, not confirmed", \
                    "A lone, unbacked cancellation: the date stands, and the student is told.", {"rumour": "cancelled"}
            else:
                return None
            self._emit("decision", f"{deadline['course']} {deadline['item']}: {summary}, still {when}",
                       deadline_id=deadline_id, before=before, status=decision.status, planning_due_at=new_planning,
                       reason=why)
            return Change(deadline_id, deadline["course"], deadline["item"], before, decision, before_planning, **flags)
        self._emit(
            "decision",
            f"{deadline['course']} {deadline['item']}: {decision.status}, plan for {when}",
            deadline_id=deadline_id,
            before=before,
            status=decision.status,
            planning_due_at=new_planning,
            reason=decision.reason,
            positions=[
                {"key": p.key, "weight": p.weight, "claims": list(p.claim_ids), "backed": p.backed}
                for p in decision.positions
            ],
        )
        if self.calendar is not None:
            self.calendar.write()
        return Change(deadline_id, deadline["course"], deadline["item"], before, decision, before_planning)

    def rebuild(self) -> int:
        """Recompute every deadline from the checked sortings, in message time order.

        Cases survive it: claims a case added (a course outline's page) are put back, and
        each case is re-linked to the rebuilt deadline for the same course and kind of work.
        """
        links = self.store.case_links()
        extras = self.store.extra_claims()
        self.store.clear_deadlines()
        count = 0
        for row in self.store.verified_sortings(("deadline", "change")):
            message = self.store.message(row["message_id"])
            if message is None:
                continue
            fields = json.loads(row["fields"])
            due_at = datetime.fromisoformat(fields["due_at"]) if fields.get("due_at") else None
            sorting = Sorting(
                message_id=row["message_id"],
                kind=row["kind"],
                course=row["course"] or "",
                quote=row["quote"] or "",
                due_text=fields.get("due_text", ""),
                basis=fields.get("basis", "unknown"),
                direction=fields.get("direction", "neutral"),
                model=row["model"] or "",
            )
            checked = CheckedSorting(
                sorting, True, "", row["quote"] or "", row["course"] or "", due_at, bool(fields.get("due_has_time"))
            )
            self.consider(message, sorting, checked)
            count += 1
        touched = set()
        for claim in extras:
            row = self.store.find_deadline(claim["course"], claim["item"])
            deadline_id = row["id"] if row else self.store.create_deadline(claim["course"], claim["item"], self.clock.now())
            due_at = datetime.fromisoformat(claim["due_at"].replace("Z", "+00:00")) if claim["due_at"] else None
            self.store.add_claim(deadline_id=deadline_id, message_id=claim["message_id"], due_text=claim["due_text"],
                                 due_at=due_at, basis=claim["basis"], direction=claim["direction"], quote=claim["quote"])
            touched.add(deadline_id)
            count += 1
        for deadline_id in touched:
            self.recompute(deadline_id)
        for link in links:
            row = self.store.find_deadline(link["course"], link["item"])
            self.store.relink_case(link["id"], row["id"] if row else None)
        if self.calendar is not None:
            self.calendar.write()
        return count


def open_numbered(store: Store, course: str, work: str):
    """The one open, numbered piece of this work for the course ("assignment 3" for "assignment"), or None
    if there's none, or more than one to choose from."""
    siblings = [d for d in store.all_deadlines() if d["course"] == course and d["item"].startswith(f"{work} ")
                and d["status"] not in ("cancelled", "past")]
    return siblings[0] if len(siblings) == 1 else None


def _cancel_rumour(evidence: list[Evidence], decision: Decision) -> bool:
    """The claim just added says it's cancelled, nothing official or written backs it, the date still
    stands, and it's the first such claim (an echo of the rumour isn't news)."""
    if decision.status not in ("settled", "disputed") or decision.planning_due_at is None or not evidence:
        return False
    newest = max(evidence, key=lambda e: e.claim_id)
    first = sum(1 for e in evidence if e.cancels) == 1
    return newest.cancels and not newest.from_official and not newest.has_document and first


def _newly_confirmed(evidence: list[Evidence], decision: Decision) -> bool:
    """The claim just added is from a rep or the official group, says the settled date, and nobody
    official had said that date before. A classmate's date the rep then repeats is news: it's confirmed."""
    if decision.status != "settled" or decision.settled_due_at is None or not evidence:
        return False
    newest = max(evidence, key=lambda e: e.claim_id)
    key = decision.settled_due_at.isoformat()
    official_at_date = [e for e in evidence if e.from_official and e.position == key]
    return newest in official_at_date and len(official_at_date) == 1
