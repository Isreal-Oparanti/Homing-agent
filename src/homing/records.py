"""The one record shape every input becomes.

A line in a WhatsApp export, a Telegram message, an email in the drop folder:
each one becomes a Message, so everything after this point handles one shape.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class AttachmentKind(StrEnum):
    DOCUMENT = "document"
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO = "video"
    STICKER = "sticker"
    OTHER = "other"


@dataclass(frozen=True)
class Attachment:
    """A file sent with a message.

    filename is the name the source gives. It's None when WhatsApp left the
    media out of the export and kept no name. location says where the file is
    when it was included: a file path, or "<zip path>::<member>" inside a zip.
    display_name drops the number prefix iPhone exports add to file names.
    """

    filename: str | None
    kind: AttachmentKind
    included: bool
    location: str | None = None
    display_name: str | None = None


@dataclass(frozen=True)
class Sorting:
    """The model's label for one message, before code has checked it.

    missing=True means the model skipped the message: it's dropped, never guessed.
    """

    message_id: str
    kind: str
    course: str
    quote: str
    due_text: str
    basis: str
    direction: str
    model: str
    missing: bool = False


@dataclass(frozen=True)
class Message:
    """One message from any source.

    id is stable: reading the same export twice gives the same ids, so a
    replayed run can be compared with the first one.
    sender is None for system lines ("Ada added Tolu", "Messages and calls
    are end-to-end encrypted").
    """

    id: str
    source: str
    channel: str
    sender: str | None
    sent_at: datetime
    text: str
    attachments: tuple[Attachment, ...] = ()
    is_system: bool = False
    is_deleted: bool = False
    is_edited: bool = False
    reply_to: str | None = None  # the id of the message this one replies to (live Telegram only; not stored)


@dataclass(frozen=True)
class Page:
    """One page of a study file's text: a PDF page, a slide, a Word page, or a part of plain text."""

    number: int
    text: str
