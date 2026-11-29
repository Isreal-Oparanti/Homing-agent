"""The evidence rules: who to believe when people disagree. See docs/05-verification.md#evidence-rules.

Pure code. The model never decides a status. Given every claim about one deadline,
decide() returns the status, the date to plan for, and a plain reason.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

CANCELS = re.compile(
    r"\b(cancel+ed|cancel+ation|cancel|called off|scrapped|no longer (holding|holds|coming)|"
    r"won'?t (hold|be holding)|will not (hold|be holding)|not holding)\b",
    re.IGNORECASE,
)
LECTURER_SAID = re.compile(
    r"\b(dr|prof|lecturer|sir|ma'?am|hod|the man|the woman|the lecturer)\b[^.\n]{0,40}"
    r"\b(said|says|told|announced|mentioned|confirmed|changed|moved)\b",
    re.IGNORECASE,
)
OFFICIAL_RELAY = re.compile(r"\bofficial (group|page|gc|platform|channel)\b", re.IGNORECASE)

CANCELLED = "cancelled"
SETTLE_MARGIN = 3  # (confirm on real conflicts)
DISPUTE_MIN = 2  # a position needs this much weight, without the newest bonus, to dispute


@dataclass(frozen=True)
class Evidence:
    claim_id: int
    sender: str | None
    sent_at: datetime
    due_at: datetime | None
    basis: str
    cancels: bool = False
    from_official: bool = False
    relayed_official: bool = False
    lecturer_quoted: bool = False
    has_document: bool = False
    trusted: bool = False  # a classmate the student said they trust on dates (never a rep)

    @property
    def position(self) -> str | None:
        if self.cancels:
            return CANCELLED
        return self.due_at.isoformat() if self.due_at else None


@dataclass(frozen=True)
class Position:
    key: str
    due_at: datetime | None
    weight: int
    base_weight: int
    claim_ids: tuple[int, ...]
    backed: bool  # the rep, the official channel or a document stands behind it


@dataclass(frozen=True)
class Decision:
    status: str  # settled, disputed, cancelled, past, undated
    planning_due_at: datetime | None
    settled_due_at: datetime | None
    positions: tuple[Position, ...]
    weights: dict[int, int]
    reason: str


def _base_weight(claim: Evidence, claims: list[Evidence]) -> int:
    if claim.from_official:
        weight = 3
    elif claim.relayed_official:
        weight = 2
    elif claim.basis == "first_hand":
        weight = 2
    else:
        weight = 1
    if claim.lecturer_quoted and claim.basis == "first_hand":
        weight += 1
    if claim.has_document:
        weight += 2
    if claim.trusted:
        weight += 1  # one input among the others: it never makes a claim "backed"
    agreeing = {
        other.sender
        for other in claims
        if other.claim_id != claim.claim_id
        and other.position == claim.position
        and other.sender != claim.sender
    }
    return weight + min(len(agreeing), 2)


def claim_weights(claims: list[Evidence]) -> tuple[dict[int, int], dict[int, int]]:
    """(weights with the newest-claim bonus, weights without it)."""
    base = {c.claim_id: _base_weight(c, claims) for c in claims}
    full = dict(base)
    # A lone, unbacked "it's cancelled" can't move the date, so it can't take the newest claim's bonus
    # either: in the demo it took it from the rep's update and re-opened a settled date (29 Nov).
    counted = [c for c in claims if not (c.cancels and not c.from_official and not c.has_document)]
    if len(counted) > 1:
        newest = max(c.sent_at for c in counted)
        for c in counted:
            if c.sent_at == newest:
                full[c.claim_id] += 1
    return full, base


def decide(claims: list[Evidence], now: datetime) -> Decision:
    weights, base = claim_weights(claims)
    groups: dict[str, list[Evidence]] = {}
    for claim in claims:
        if claim.position is not None:
            groups.setdefault(claim.position, []).append(claim)

    # Who spoke last. When it's the rep or the official group, their side wins a tie: their newest word
    # (often passing on the lecturer's change) replaces the older claims, an older document included.
    counted = [c for c in claims if not (c.cancels and not c.from_official and not c.has_document)]
    newest_at = max((c.sent_at for c in counted), default=None)
    last_word = {c.position for c in counted if c.from_official and c.sent_at == newest_at}
    positions = sorted(
        (
            Position(
                key=key,
                due_at=None if key == CANCELLED else members[0].due_at,
                weight=max(weights[c.claim_id] for c in members),
                base_weight=max(base[c.claim_id] for c in members),
                claim_ids=tuple(c.claim_id for c in members),
                backed=any(c.from_official or c.has_document for c in members),
            )
            for key, members in groups.items()
        ),
        key=lambda p: (-p.weight, p.key not in last_word, p.due_at or datetime.max.replace(tzinfo=now.tzinfo)),
    )
    if not positions:
        return Decision("undated", None, None, (), weights, "No claim gives a date that can be read.")

    top = positions[0]
    dated = [p for p in positions if p.due_at is not None]
    earliest = min(dated, key=lambda p: p.due_at) if dated else None
    # Less work than some other claim: cancelled, or later than any date anyone gave.
    less_work = top.key == CANCELLED or (
        earliest is not None and top.due_at is not None and top.due_at > earliest.due_at
    )

    def disputes(p: Position) -> bool:
        if p.base_weight >= DISPUTE_MIN:
            return True
        # Playing safe: when the claim of less work has no rep, official channel or document
        # behind it, any earlier date, however weakly backed, disputes it. A weak claim of
        # less work still can't dispute a strong earlier date, and a weak "isn't it Thursday?"
        # can't dispute the rep.
        return (
            less_work
            and not top.backed
            and p.due_at is not None
            and (top.due_at is None or p.due_at < top.due_at)
        )

    rivals = [p for p in positions[1:] if disputes(p)]

    if not rivals:
        if top.key == CANCELLED:
            if top.backed:
                status, settled = "cancelled", None
                reason = "Cancelled, and the rep, the official channel or a document says so."
            else:
                status, settled = "undated", None
                reason = "Only a cancellation nobody official has confirmed, and no date."
        else:
            status, settled = "settled", top.due_at
            ignored = len(positions) - 1
            reason = "Every claim with real weight agrees." + (
                f" {ignored} weaker claim(s) noted but not enough to dispute it." if ignored else ""
            )
    else:
        second = rivals[0]
        margin = top.weight - second.weight
        by_id = {c.claim_id: c for c in claims}
        newest_rival = max(by_id[i].sent_at for p in rivals for i in p.claim_ids)
        official_update = any(
            by_id[i].from_official and by_id[i].sent_at > newest_rival for i in top.claim_ids
        )
        if (margin >= SETTLE_MARGIN and (not less_work or top.backed)) or (official_update and margin >= 0):
            status = CANCELLED if top.key == CANCELLED else "settled"
            settled = top.due_at
            if official_update and margin < SETTLE_MARGIN:
                reason = ("The rep or the official channel spoke after everyone else, and their side is at least "
                          "as heavy.")
            else:
                reason = f"The strongest claim outweighs the rest by {margin}."
                if less_work:
                    reason += " It means less work, and the rep, the official channel or a document backs it."
        else:
            status, settled = "disputed", None
            if margin >= SETTLE_MARGIN:
                reason = "The strongest claim means less work, and nobody official or no document backs it yet."
            else:
                reason = f"The claims are too close to call (weights {top.weight} and {second.weight})."

    if status == "settled":
        planning = settled
    else:
        # The earliest date anyone gave: being early costs nothing, being late costs marks.
        planning = earliest.due_at if earliest else None
        if status == "disputed" and planning is not None:
            reason += " Planning for the earliest believable date, since being early costs nothing."

    if status in ("settled", "disputed") and planning is not None and planning < now:
        status = "past"
    return Decision(status, planning, settled, tuple(positions), weights, reason)
