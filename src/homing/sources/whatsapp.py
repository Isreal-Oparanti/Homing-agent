"""Read WhatsApp "Export chat" files into Message records.

WhatsApp gives no allowed way for a bot to read a group, so exports are how
real class chats come in. This reader handles what Android and iPhone write:
24-hour and 12-hour times, day-first and month-first dates, messages over
several lines, media left out or attached, deleted and edited messages, and
WhatsApp's own system lines.

Exports are untrusted data. This module reads the chat text and checks which
attached files are present. It never extracts, opens or runs them.
"""

from __future__ import annotations

import hashlib
import re
import zipfile
from collections import Counter
from datetime import datetime, tzinfo
from pathlib import Path, PurePosixPath

from homing.records import Attachment, AttachmentKind, Message

SOURCE = "whatsapp-export"
MAX_CHAT_BYTES = 200 * 1024 * 1024


class ExportError(Exception):
    """The path isn't a WhatsApp export this reader can use."""


# WhatsApp wraps names, media lines and system lines in invisible direction
# marks, and puts a narrow no-break space before AM/PM. Drop the marks and
# turn the unusual spaces into plain ones before matching anything.
_CLEAN = {
    **dict.fromkeys(
        map(ord, "‎‏‪‫‬‭‮⁦⁧⁨⁩﻿"),
        None,
    ),
    0x202F: " ",
    0x00A0: " ",
    0x2009: " ",
}

_DATE = r"(?P<date>\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4})"
_TIME = r"(?P<time>\d{1,2}[:.]\d{2}(?:[:.]\d{2})?(?: ?[AaPp]\.? ?[Mm]\.?)?)"
# iPhone:  [27/11/2026, 09:15:10] Ada: text
_IOS_LINE = re.compile(rf"^\[{_DATE},? {_TIME}\] (?P<rest>.*)$")
# Android: 27/11/2026, 09:15 - Ada: text
_ANDROID_LINE = re.compile(rf"^{_DATE},? {_TIME} [-–] (?P<rest>.*)$")
_TIME_PARTS = re.compile(r"(\d{1,2})[:.](\d{2})(?:[:.](\d{2}))?(?: ?([AaPp])\.? ?[Mm]\.?)?")

# iPhone writes system lines as if the group itself sent them.
_SYSTEM = re.compile(
    r"messages and calls are end-to-end encrypted|created (?:this )?group|"
    r"changed (?:the|this group's) (?:subject|group name|group description|description|icon|settings)|"
    r"joined using this group's invite link|security code (?:with .+ )?changed|"
    r"changed their phone number|(?:is|are|you're) now an admin|"
    r"\badded\b|\bremoved\b|\bleft$|disappearing messages",
    re.IGNORECASE,
)

_MEDIA_OMITTED = "<Media omitted>"
_FILE_ATTACHED = re.compile(r"^(?P<file>.+?) \(file attached\)$")
_IOS_ATTACHED = re.compile(r"<attached: (?P<file>[^>]+)>")
_IOS_DOC_OMITTED = re.compile(r"^(?P<file>.+?)(?: • .*?)? document omitted$")
_IOS_MEDIA_OMITTED = re.compile(
    r"^(?P<kind>image|video|audio|sticker|GIF|Contact card|vCard) omitted$", re.IGNORECASE
)
_IOS_NUMBER_PREFIX = re.compile(r"^\d{8}-")
_DELETED = {"This message was deleted", "This message was deleted.", "You deleted this message"}
_EDITED = "<This message was edited>"
_EXPORT_PREFIX = re.compile(r"^WhatsApp Chat(?: with| -)\s*", re.IGNORECASE)
_DOWNLOAD_COPY = re.compile(r"\s\(\d+\)$")

_KIND_BY_EXTENSION = {
    **dict.fromkeys(
        "pdf doc docx ppt pptx pps ppsx xls xlsx csv txt rtf odt odp ods epub md".split(),
        AttachmentKind.DOCUMENT,
    ),
    **dict.fromkeys("jpg jpeg png webp heic gif bmp".split(), AttachmentKind.IMAGE),
    **dict.fromkeys("opus mp3 m4a aac ogg wav amr".split(), AttachmentKind.AUDIO),
    **dict.fromkeys("mp4 mov 3gp mkv avi webm".split(), AttachmentKind.VIDEO),
}
_KIND_BY_WORD = {
    "image": AttachmentKind.IMAGE,
    "gif": AttachmentKind.IMAGE,
    "video": AttachmentKind.VIDEO,
    "audio": AttachmentKind.AUDIO,
    "sticker": AttachmentKind.STICKER,
}


def kind_for_filename(name: str) -> AttachmentKind:
    upper = name.upper()
    if upper.startswith("STK-") or "-STICKER-" in upper:
        return AttachmentKind.STICKER
    extension = PurePosixPath(name).suffix.lower().lstrip(".")
    return _KIND_BY_EXTENSION.get(extension, AttachmentKind.OTHER)


def channel_from_filename(name: str) -> str:
    """'WhatsApp Chat with CSC 505.txt' or 'WhatsApp Chat - CSC 505.zip' -> 'CSC 505'."""
    stem = name
    if name.lower().endswith((".txt", ".zip")):
        stem = name[:-4]
    stem = _DOWNLOAD_COPY.sub("", stem)
    return _EXPORT_PREFIX.sub("", stem).strip() or stem


def read_export(
    path: str | Path,
    *,
    channel: str | None = None,
    tz: tzinfo | None = None,
    day_first: bool | None = None,
) -> list[Message]:
    """Read an export given as a .txt file, a .zip, or an unzipped folder."""
    p = Path(path)
    if not p.exists():
        raise ExportError(f"Nothing at {p}")
    if p.is_dir():
        text, media, name = _from_folder(p)
    elif p.suffix.lower() == ".zip":
        text, media, name = _from_zip(p)
    else:
        text, media, name = _from_text_file(p)
    return parse_export_text(text, channel or name, tz=tz, day_first=day_first, media=media)


def parse_export_text(
    text: str,
    channel: str,
    *,
    tz: tzinfo | None = None,
    day_first: bool | None = None,
    media: dict[str, str] | None = None,
) -> list[Message]:
    """Turn the text of one export into messages.

    day_first only matters when every date in the file could be read either
    way (no day above 12). Left as None, such files are read day-first, as
    phones set to Nigerian or British English write them.
    media maps file names present in the export to where they are.
    """
    media = media or {}
    entries: list[list[str]] = []  # [date, time, rest, original line]
    for raw in text.splitlines():
        line = raw.translate(_CLEAN)
        found = _IOS_LINE.match(line) or _ANDROID_LINE.match(line)
        if found:
            entries.append([found["date"], found["time"], found["rest"], line])
        elif entries:
            entries[-1][2] += "\n" + line
        # Lines before the first dated line carry nothing we can place.

    if not entries:
        return []

    order = _date_order([entry[0] for entry in entries], day_first)
    parsed: list[tuple[datetime, str]] = []
    for date_text, time_text, rest, line in entries:
        try:
            sent_at = _to_datetime(date_text, time_text, order, tz)
        except ValueError:
            # Looked like a new message but its date can't be real, so it's
            # part of the message before it.
            if parsed:
                parsed[-1] = (parsed[-1][0], parsed[-1][1] + "\n" + line)
            continue
        parsed.append((sent_at, rest))

    messages: list[Message] = []
    seen: Counter[str] = Counter()
    for sent_at, rest in parsed:
        sender, body = _split_sender(rest)
        is_system = sender is None
        if sender is not None and sender == channel and _SYSTEM.search(body):
            sender, is_system = None, True

        if is_system:
            body_text, attachments, deleted, edited = body.strip(), (), False, False
        else:
            body_text, attachments, deleted, edited = _read_body(body, media)

        key = "\x1f".join(
            [SOURCE, channel, sent_at.isoformat(), sender or "", body_text]
            + [a.filename or "" for a in attachments]
        )
        seen[key] += 1
        message_id = hashlib.sha256(f"{key}\x1f{seen[key]}".encode()).hexdigest()[:16]
        messages.append(
            Message(
                id=message_id,
                source=SOURCE,
                channel=channel,
                sender=sender,
                sent_at=sent_at,
                text=body_text,
                attachments=attachments,
                is_system=is_system,
                is_deleted=deleted,
                is_edited=edited,
            )
        )
    return messages


def _split_sender(rest: str) -> tuple[str | None, str]:
    head, separator, tail = rest.partition(": ")
    if not separator:
        return None, rest
    # System lines can contain ": " too, e.g. a new group name in quotes.
    if len(head) > 60 or '"' in head or "“" in head or "\n" in head:
        return None, rest
    return head.strip(), tail


def _read_body(
    body: str, media: dict[str, str]
) -> tuple[str, tuple[Attachment, ...], bool, bool]:
    text = body.rstrip()
    edited = False
    if text.endswith(_EDITED):
        text = text[: -len(_EDITED)].rstrip()
        edited = True
    if text in _DELETED:
        return "", (), True, edited

    attachments: list[Attachment] = []
    first, _, rest = text.partition("\n")
    first = first.strip()
    if first == _MEDIA_OMITTED:
        attachments.append(Attachment(filename=None, kind=AttachmentKind.OTHER, included=False))
        text = rest
    elif match := _FILE_ATTACHED.match(first):
        attachments.append(_attachment(match["file"], media))
        text = rest
    elif match := _IOS_MEDIA_OMITTED.match(first):
        kind = _KIND_BY_WORD.get(match["kind"].lower(), AttachmentKind.OTHER)
        attachments.append(Attachment(filename=None, kind=kind, included=False))
        text = rest
    elif match := _IOS_DOC_OMITTED.match(first):
        name = match["file"].strip()
        kind = kind_for_filename(name)
        attachments.append(
            Attachment(
                filename=name,
                kind=kind if kind is not AttachmentKind.OTHER else AttachmentKind.DOCUMENT,
                included=False,
                display_name=_IOS_NUMBER_PREFIX.sub("", name),
            )
        )
        text = rest

    for match in _IOS_ATTACHED.finditer(text):
        attachments.append(_attachment(match["file"].strip(), media))
    text = _IOS_ATTACHED.sub("", text).strip()
    return text, tuple(attachments), False, edited


def _attachment(name: str, media: dict[str, str]) -> Attachment:
    location = media.get(name)
    return Attachment(
        filename=name,
        kind=kind_for_filename(name),
        included=location is not None,
        location=location,
        display_name=_IOS_NUMBER_PREFIX.sub("", name),
    )


def _date_order(dates: list[str], day_first: bool | None) -> str:
    """Work out how the file writes dates, by majority, so one odd line can't flip it."""
    split = [re.split(r"[/.\-]", d) for d in dates]
    if sum(len(p[0]) == 4 for p in split) > len(split) / 2:
        return "ymd"
    if day_first is not None:
        return "dmy" if day_first else "mdy"
    numbers = [[int(x) for x in p] for p in split]
    day_first_votes = sum(1 for a, b, _ in numbers if 12 < a <= 31 and b <= 12)
    month_first_votes = sum(1 for a, b, _ in numbers if 12 < b <= 31 and a <= 12)
    return "mdy" if month_first_votes > day_first_votes else "dmy"


def _to_datetime(date_text: str, time_text: str, order: str, tz: tzinfo | None) -> datetime:
    a, b, c = (int(x) for x in re.split(r"[/.\-]", date_text))
    if order == "ymd":
        year, month, day = a, b, c
    elif order == "dmy":
        day, month, year = a, b, c
    else:
        month, day, year = a, b, c
    if year < 100:
        year += 2000

    parts = _TIME_PARTS.fullmatch(time_text.strip())
    if parts is None:
        raise ValueError(f"unreadable time {time_text!r}")
    hour, minute, second = int(parts[1]), int(parts[2]), int(parts[3] or 0)
    if parts[4]:
        hour = hour % 12 + (12 if parts[4].lower() == "p" else 0)
    return datetime(year, month, day, hour, minute, second, tzinfo=tz)


def _decode(data: bytes) -> str:
    return data.decode("utf-8-sig", errors="replace")


def _from_text_file(p: Path) -> tuple[str, dict[str, str], str]:
    if p.stat().st_size > MAX_CHAT_BYTES:
        raise ExportError(f"{p.name} is larger than {MAX_CHAT_BYTES // (1024 * 1024)} MB")
    text = _decode(p.read_bytes())
    # Android saves media next to the chat file when you export to a folder.
    media = {f.name: str(f) for f in p.parent.iterdir() if f.is_file() and f != p}
    return text, media, channel_from_filename(p.name)


def _from_folder(p: Path) -> tuple[str, dict[str, str], str]:
    texts = [f for f in p.iterdir() if f.is_file() and f.suffix.lower() == ".txt"]
    named = [f for f in texts if f.name == "_chat.txt" or f.name.startswith("WhatsApp Chat")]
    candidates = named or texts
    if len(candidates) != 1:
        raise ExportError(
            f"Expected one chat .txt file in {p}, found {len(candidates)}. Pass the file itself."
        )
    chat = candidates[0]
    if chat.stat().st_size > MAX_CHAT_BYTES:
        raise ExportError(f"{chat.name} is larger than {MAX_CHAT_BYTES // (1024 * 1024)} MB")
    text = _decode(chat.read_bytes())
    media = {f.name: str(f) for f in p.iterdir() if f.is_file() and f != chat}
    name = channel_from_filename(chat.name if chat.name != "_chat.txt" else p.name)
    return text, media, name


def _from_zip(p: Path) -> tuple[str, dict[str, str], str]:
    try:
        archive = zipfile.ZipFile(p)
    except zipfile.BadZipFile as error:
        raise ExportError(f"{p.name} isn't a readable zip file") from error
    with archive:
        members = [info for info in archive.infolist() if not info.is_dir()]
        texts = [m for m in members if PurePosixPath(m.filename).suffix.lower() == ".txt"]
        named = [
            m
            for m in texts
            if PurePosixPath(m.filename).name == "_chat.txt"
            or PurePosixPath(m.filename).name.startswith("WhatsApp Chat")
        ]
        candidates = named or texts
        if len(candidates) != 1:
            raise ExportError(f"Expected one chat .txt file in {p.name}, found {len(candidates)}")
        chat = candidates[0]
        # Read with a cap rather than trusting the size the zip declares.
        with archive.open(chat) as handle:
            data = handle.read(MAX_CHAT_BYTES + 1)
        if len(data) > MAX_CHAT_BYTES:
            raise ExportError(f"The chat in {p.name} is larger than the limit")
        media = {
            PurePosixPath(m.filename).name: f"{p}::{m.filename}" for m in members if m is not chat
        }
    chat_name = PurePosixPath(chat.filename).name
    name = channel_from_filename(chat_name if chat_name != "_chat.txt" else p.name)
    return _decode(data), media, name
