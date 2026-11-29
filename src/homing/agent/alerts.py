"""When something can't wait for the next brief. See docs/03-agent-loop.md#alerts.

An alert goes out at once only if the deadline is due within ALERT_WINDOW and it's new,
its date moved, it became disputed, it was cancelled, or a rep or the official group
confirmed a date only classmates had given. Everything else waits for a brief.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from homing.agent import messages, replies
from homing.agent.deadlines import Change

ALERT_WINDOW = timedelta(days=7)


async def alert_if_needed(change: Change, store, notifier, clock, tz) -> bool:
    """Send an alert for a deadline change, if it can't wait. Used by live runs and replays."""
    reason = why_alert(change, clock.now())
    if reason is None:
        return False
    if reason == "cancel rumour":
        text = replies.cancel_rumour(store.deadline(change.deadline_id), store.claims_for(change.deadline_id), tz,
                                     clock.now(), reps=store.get_profile("reps", []),
                                     trusted=store.get_profile("trusted", []))
        return await notifier.send(text, kind="alert")
    text = messages.alert(
        reason,
        store.deadline(change.deadline_id),
        store.claims_for(change.deadline_id),
        tz,
        clock.now(),
        before_planning=change.before_planning,
        reps=store.get_profile("reps", []),
        trusted=store.get_profile("trusted", []),
        officials=store.get_profile("official_channels", []),
    )
    return await notifier.send(text, kind="alert")


def why_alert(change: Change, now: datetime) -> str | None:
    """The reason to alert now, or None if it can wait."""
    decision = change.decision
    if decision.status not in ("settled", "disputed", "cancelled"):
        return None
    planning = decision.planning_due_at
    if planning is None or planning < now or planning - now > ALERT_WINDOW:
        return None
    if change.confirmed:
        return "confirmed"
    if change.rumour:
        return "cancel rumour"
    if decision.status == "cancelled":
        return "cancelled"
    if decision.status == "disputed" and change.before != "disputed":
        return "now disputed"
    if change.before in ("undated", "past") or change.before_planning is None:
        return "new, and due soon"
    if decision.status == "settled" and change.before == "disputed":
        return "settled"
    return "date changed"
