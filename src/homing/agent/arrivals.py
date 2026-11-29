"""What happens when something arrives that may matter to open work: a photo to read, a file or
message that may be the assignment question. Shared by live runs and replays, so the demo behaves
exactly like the bot. See agent/new_info.py and reading/photo.py.

A file is checked when its own message is sorted, in posting order, so the messages before it
(the rep's due date, say) have always been handled first.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import tzinfo
from pathlib import Path

from homing.agent import messages, new_info, replies
from homing.agent.case_desk import CaseDesk
from homing.audit.trace import Trace
from homing.clock import Clock
from homing.llm.gateway import BudgetExceeded, Gateway, ModelError
from homing.privacy import Masker
from homing.reading.pages import Reading
from homing.reading.photo import read_photo
from homing.records import Message, Page
from homing.store.repo import Store
from homing.verify.injection import screen

PHOTO_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp")


class Arrivals:
    def __init__(self, store: Store, gateway: Gateway | None, *, read_model: str, check_model: str,
                 masker: Masker, notifier, desk: CaseDesk | None, library_root: Path, tz: tzinfo, clock: Clock,
                 trace: Trace, after_add: Callable[[], Awaitable[None]] | None = None) -> None:
        self.store = store
        self.gateway = gateway
        self.read_model = read_model
        self.check_model = check_model
        self.masker = masker
        self.notifier = notifier
        self.desk = desk
        self.library_root = library_root
        self.tz = tz
        self.clock = clock
        self.trace = trace
        self.after_add = after_add  # replays run the case inline, so every replay takes the same steps

    async def filed(self, message: Message, material_id: int, name: str) -> None:
        """A file or photo was filed: read a photo's words, then see if it's the work for something open."""
        material = self.store.material(material_id)
        if material is None:
            return
        path = Path(material["path"])
        if path.suffix.lower() in PHOTO_SUFFIXES and not self.store.pages_of(material_id):
            await self._read_photo(material_id, path, name)
        work = await new_info.detect_file(self.store, message, material_id, name, self.gateway, self.check_model,
                                          self.masker)
        if work is not None:
            await self.tell(work)

    async def _read_photo(self, material_id: int, path: Path, name: str) -> None:
        if self.gateway is None:
            return
        try:
            reading = await read_photo(self.gateway, self.read_model, path)
        except BudgetExceeded:
            raise
        except ModelError as error:
            self.trace.emit("file_failed", f"couldn't read the photo {name}: {str(error)[:160]}", material_id=material_id)
            return
        if reading is None or not reading.text:
            self.trace.emit("tool_result", f"{name}: no words to read on the photo", tool="photo.read",
                            material_id=material_id)
            return
        flags = screen(reading.text)  # a photo can carry text aimed at an AI, like any file
        page = Reading(status="read", unit="page", pages=(Page(1, reading.text),),
                       reason="read from a photo by the model", flags=("from_photo", *flags),
                       flagged=(1,) if flags else ())
        self.store.save_reading(material_id, status=page.status, reason=page.reason, unit=page.unit, pages=page.pages,
                                text_sha=page.text_sha, flags=page.flags, flagged=page.flagged)
        self.trace.emit("tool_result", f"read the photo {name}: {len(reading.text.splitlines())} lines ({reading.kind})",
                        tool="photo.read", material_id=material_id, kind=reading.kind, flags=list(flags))

    async def tell(self, work: new_info.NewWork) -> None:
        """Tell the student (with the file itself when it came as one) and give the words to the kit."""
        reps, trusted = self.store.get_profile("reps", []), self.store.get_profile("trusted", [])
        name = messages.title(work.deadline["course"], work.deadline["item"])
        who = f"{messages.who({'sender': work.message.sender}, reps, trusted)}, {work.message.channel}"
        added = self.desk.add_work(work.deadline["id"], new_info.note_for(work, who),
                                   f"new information arrived from {work.message.sender}") if self.desk else False
        self.trace.emit("new_work", f"{name}: {'new information' if work.sure else 'might be new information'} "
                        f"from {work.message.channel} ({work.why})" + (", added to the kit" if added else ""),
                        message_id=work.message.id, deadline_id=work.deadline["id"], file=bool(work.path),
                        readable=work.readable, added=added, sure=work.sure, lead=work.why)
        if self.notifier is not None:
            if work.sure:
                text = replies.work_out(work, self.tz, self.clock.now(), added=added, reps=reps, trusted=trusted)
            else:
                text = replies.maybe_work(work, self.tz, self.clock.now(), reps=reps, trusted=trusted)
            if await self.notifier.send(text, kind="alert") and work.path is not None:
                await self.notifier.send_document(work.path, root=self.library_root,
                                                  caption=f"{name}, as {work.message.sender} posted it")
        if added and self.after_add is not None:
            await self.after_add()
