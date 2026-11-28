"""When something can't wait for the next brief. See docs/03-agent-loop.md#alerts.

An alert goes out at once only if the deadline is due within ALERT_WINDOW and it's new,
its date moved, it became disputed, or it was cancelled. Everything else waits for a brief.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from homing.agent.deadlines import Change
from homing.agent.judge import explain

ALERT_WINDOW = timedelta(days=7)


async def alert_if_needed(change: Change, store, notifier, clock, tz) -> bool:
    """Send an alert for a deadline change, if it can't wait. Used by live runs and replays."""
    reason = why_alert(change, clock.now())
    if reason is None:
        return False
    deadline = store.deadline(change.deadline_id)
    text = explain(deadline, store.claims_for(change.deadline_id), tz)
    return await notifier.send(f"{text}\n\n(Why now: {reason}.)", kind="alert")


def why_alert(change: Change, now: datetime) -> str | None:
    """The reason to alert now, or None if it can wait."""
    decision = change.decision
    if decision.status not in ("settled", "disputed", "cancelled"):
        return None
    planning = decision.planning_due_at
    if planning is None or planning < now or planning - now > ALERT_WINDOW:
        return None
    if decision.status == "cancelled":
        return "cancelled"
    if decision.status == "disputed" and change.before != "disputed":
        return "now disputed"
    if change.before in ("undated", "past") or change.before_planning is None:
        return "new, and due soon"
    if decision.status == "settled" and change.before == "disputed":
        return "settled"
    return "date changed"
