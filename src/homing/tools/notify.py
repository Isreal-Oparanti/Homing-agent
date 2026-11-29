"""Messages to the student: the only outward action Homing takes. See docs/07-security-privacy.md.

send() refuses any chat but the student's, and alerts stop at a daily cap (a runaway guard),
with one message saying so when it's reached.
Everything sent is stored in `deliveries` and traced.
"""

from __future__ import annotations

import asyncio
from datetime import tzinfo
from pathlib import Path

import httpx

from homing.agent.messages import to_plain
from homing.agent.replies import cap_notice
from homing.audit.trace import Trace
from homing.clock import Clock
from homing.sources.telegram import TelegramClient, TelegramError
from homing.store.repo import Store
from homing.verify.policy import GuardBlocked, require_inside, require_recipient, require_under_cap

# A guard against a runaway loop, not a quiet hour: repeats are already dropped before an alert
# is made, so every alert is news. 5 a day silently held back real news in the live test (29 Nov).
ALERT_CAP = 30


class Notifier:
    def __init__(
        self,
        client: TelegramClient,
        student_id: str,
        store: Store,
        trace: Trace | None,
        clock: Clock,
        tz: tzinfo,
        *,
        run_id: str | None = None,
        alert_cap: int = ALERT_CAP,
    ) -> None:
        self.client = client
        self.student_id = student_id
        self.store = store
        self.trace = trace
        self.clock = clock
        self.tz = tz
        self.run_id = run_id
        self.alert_cap = alert_cap

    def _emit(self, type_: str, summary: str, **detail: object) -> None:
        if self.trace is not None:
            self.trace.emit(type_, summary, tool="notify.send", **detail)

    async def send(self, text: str, *, kind: str = "alert", chat_id: str | int | None = None) -> bool:
        target = self.student_id if chat_id is None else chat_id
        self._emit("tool_call", f"send a {kind}", kind=kind, length=len(text))
        midnight = self.clock.now().astimezone(self.tz).replace(hour=0, minute=0, second=0, microsecond=0)
        try:
            require_recipient(target, self.student_id)
            if kind == "alert":
                require_under_cap(self.store.deliveries_since("alert", midnight), self.alert_cap)
        except GuardBlocked as blocked:
            self._emit("guard_blocked", blocked.reason, kind=kind)
            if kind == "alert" and self.store.deliveries_since("cap_notice", midnight) == 0:
                await self.send(cap_notice(self.alert_cap), kind="cap_notice")  # never silent: say so, once a day
            return False
        sent = None
        html = True
        for attempt in (1, 2):
            try:
                sent = await self.client.send_message(target, text if html else to_plain(text), html=html)
                break
            except (TelegramError, httpx.HTTPError) as error:
                # A Telegram hiccup must not stop the agent: retry once, then record and move on.
                # If Telegram rejected the formatting itself, the retry goes as plain text.
                self._emit("delivery_failed", f"{kind} not delivered: {str(error)[:120]}", kind=kind, attempt=attempt)
                if "parse" in str(error).lower() or "entit" in str(error).lower():
                    html = False
                if attempt == 1:
                    await asyncio.sleep(2)
        if sent is None:
            return False
        self.store.add_delivery(
            kind=kind,
            sent_at=self.clock.now(),
            text=text,
            telegram_message_id=str(sent.get("message_id", "")),
            run_id=self.run_id,
        )
        self._emit("delivery", f"{kind} sent to the student", kind=kind, telegram_message_id=sent.get("message_id"))
        return True

    async def send_document(self, path: Path, *, root: Path, caption: str = "", kind: str = "kit") -> bool:
        """Send a file Homing wrote to the student. Only the student, and only a file inside `root`."""
        self._emit("tool_call", f"send {path.name}", kind=kind, name=path.name)
        try:
            require_recipient(self.student_id, self.student_id)
            require_inside(path, root)
        except GuardBlocked as blocked:
            self._emit("guard_blocked", blocked.reason, kind=kind)
            return False
        try:
            sent = await self.client.send_document(self.student_id, path, caption=caption)
        except (TelegramError, httpx.HTTPError, OSError) as error:
            self._emit("delivery_failed", f"{path.name} not delivered: {str(error)[:120]}", kind=kind, attempt=1)
            return False
        self.store.add_delivery(kind=kind, sent_at=self.clock.now(), text=f"[file] {path.name}",
                                telegram_message_id=str(sent.get("message_id", "")), run_id=self.run_id)
        self._emit("delivery", f"{path.name} sent to the student", kind=kind)
        return True


class ConsoleNotifier:
    """The same contract as Notifier, printed to the terminal: for judges without Telegram and for replays."""

    def __init__(self, store: Store, trace: Trace | None, clock: Clock, tz: tzinfo, *, run_id: str | None = None,
                 alert_cap: int = ALERT_CAP, out=print) -> None:
        self.store = store
        self.trace = trace
        self.clock = clock
        self.tz = tz
        self.run_id = run_id
        self.alert_cap = alert_cap
        self.out = out

    async def send(self, text: str, *, kind: str = "alert", chat_id: str | int | None = None) -> bool:
        if self.trace is not None:
            self.trace.emit("tool_call", f"send a {kind}", tool="notify.send", kind=kind, length=len(text))
        if chat_id is not None:
            if self.trace is not None:
                self.trace.emit("guard_blocked", "Homing only messages the student.", tool="notify.send")
            return False
        if kind == "alert":
            local_now = self.clock.now().astimezone(self.tz)
            midnight = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
            if self.store.deliveries_since("alert", midnight) >= self.alert_cap:
                if self.trace is not None:
                    self.trace.emit("guard_blocked", "Today's alert cap is reached.", tool="notify.send")
                if self.store.deliveries_since("cap_notice", midnight) == 0:
                    await self.send(cap_notice(self.alert_cap), kind="cap_notice")
                return False
        stamp = self.clock.now().astimezone(self.tz).strftime("%a %d %b %H:%M")
        self.out(f"\n[{stamp}] to the student ({kind}):\n{to_plain(text)}\n")
        self.store.add_delivery(kind=kind, sent_at=self.clock.now(), text=text, telegram_message_id="", run_id=self.run_id)
        if self.trace is not None:
            self.trace.emit("delivery", f"{kind} shown in the terminal", tool="notify.send", kind=kind)
        return True

    async def send_document(self, path: Path, *, root: Path, caption: str = "", kind: str = "kit") -> bool:
        try:
            require_inside(path, root)
        except GuardBlocked as blocked:
            if self.trace is not None:
                self.trace.emit("guard_blocked", blocked.reason, tool="notify.send")
            return False
        self.out(f"   📎 {path}\n")
        self.store.add_delivery(kind=kind, sent_at=self.clock.now(), text=f"[file] {path.name}", telegram_message_id="",
                                run_id=self.run_id)
        if self.trace is not None:
            self.trace.emit("delivery", f"{path.name} shown in the terminal", tool="notify.send", kind=kind)
        return True
