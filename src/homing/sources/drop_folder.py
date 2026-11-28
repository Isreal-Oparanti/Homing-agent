"""The drop folder: emails, web pages, PDFs, notes, transcripts and data files become messages.

See docs/04-ingestion.md#drop-folder-s9. Every file here is untrusted:
- text that claims one encoding but uses another is read anyway and flagged;
- a web page's hidden parts (alt text, zero-size or invisible elements) are kept out
  of what the model reads, screened, and flagged;
- broken JSON is kept as text and flagged, never silently dropped;
- nothing is run, and attachments are only copied by the library.
"""

from __future__ import annotations

import email
import email.policy
import hashlib
import json
import re
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path

from homing.records import Attachment, AttachmentKind, Message

SOURCE = "drop-folder"
MAX_TEXT = 6000
MAX_FILE_BYTES = 20 * 1024 * 1024  # bigger files are noted, not read
TEXT_SUFFIXES = {".txt", ".md", ".csv", ".json", ".vtt", ".srt", ".log"}
SUPPORTED = TEXT_SUFFIXES | {".eml", ".html", ".htm", ".pdf"}


def decode(data: bytes) -> tuple[str, list[str]]:
    """UTF-8 if it really is; otherwise Windows-1252, flagged. Never crashes."""
    try:
        return data.decode("utf-8-sig"), []
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace"), ["encoding_mismatch"]


class _PageText(HTMLParser):
    """Splits a page into what a person sees and what's hidden from them."""

    _HIDING = re.compile(
        r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0|(?:^|;)\s*(?:width|height)\s*:\s*0|"
        r"opacity\s*:\s*0(?:\.0+)?\s*(?:;|$)|color\s*:\s*(?:#fff(?:fff)?|white)\b",
        re.IGNORECASE,
    )
    _SKIP = {"script", "style", "noscript", "template"}
    _VOID = {"img", "br", "hr", "meta", "link", "input", "source", "wbr", "area", "base", "col", "embed", "track"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.visible: list[str] = []
        self.hidden: list[str] = []
        self._stack: list[tuple[str, bool]] = []

    def _hidden_now(self) -> bool:
        return any(hidden for _, hidden in self._stack)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {k: (v or "") for k, v in attrs}
        for attr in ("alt", "title", "aria-label"):
            if values.get(attr):
                self.hidden.append(values[attr])  # people mostly never see these
        if tag in self._VOID:
            return
        hidden = (
            tag in self._SKIP
            or "hidden" in values
            or values.get("aria-hidden") == "true"
            or bool(self._HIDING.search(values.get("style", "")))
        )
        self._stack.append((tag, hidden))

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index][0] == tag:
                del self._stack[index:]
                return

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if not text:
            return
        skipped = any(t in self._SKIP for t, _ in self._stack)
        if skipped:
            return
        (self.hidden if self._hidden_now() else self.visible).append(text)


def read_html(text: str) -> tuple[str, list[str]]:
    parser = _PageText()
    parser.feed(text)
    parser.close()
    return "\n".join(parser.visible), parser.hidden


def _email(data: bytes) -> tuple[str, str | None, datetime | None, list[str]]:
    message = email.message_from_bytes(data, policy=email.policy.default)
    flags: list[str] = []
    sender = str(message.get("From", "")) or None
    sent_at = None
    try:
        sent_at = parsedate_to_datetime(str(message.get("Date"))) if message.get("Date") else None
        if sent_at is not None and sent_at.tzinfo is None:
            sent_at = sent_at.replace(tzinfo=UTC)
    except (TypeError, ValueError):
        flags.append("broken_date_header")
    parts, hidden = [f"Subject: {message.get('Subject', '')}"], []
    html_visible: list[str] = []
    for part in message.walk():
        kind = part.get_content_type()
        if part.is_multipart() or part.get_content_disposition() == "attachment":
            continue
        try:
            content = part.get_content()
        except (LookupError, UnicodeDecodeError):
            content, more = decode(part.get_payload(decode=True) or b"")
            flags += more
        if not isinstance(content, str):
            continue
        if kind == "text/plain":
            parts.append(content)
        elif kind == "text/html":
            # Always check the HTML part for hidden text, even when the plain-text part is
            # what gets read: an attack can hide in the part a person never looks at.
            visible, hidden_parts = read_html(content)
            html_visible.append(visible)
            hidden += hidden_parts
        elif kind == "text/calendar":
            parts.append(content)
    if len(parts) == 1 and html_visible:  # no plain-text part: read the visible HTML
        parts += html_visible
    if hidden:
        flags.append("hidden_text")
    return "\n".join(parts), sender, sent_at, flags + ([f"hidden:{h[:200]}" for h in hidden] if hidden else [])


def read_file(path: Path, *, received_at: datetime, channel: str | None = None) -> tuple[Message, list[str]] | None:
    """One file as one Message, plus flags about how it was read. None for types we don't read."""
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        return None
    if path.stat().st_size > MAX_FILE_BYTES:
        note = Message(
            f"drop:big:{path.name}", SOURCE, channel or path.parent.name, "file", received_at,
            f"[file: {path.name}]\n[not read: over {MAX_FILE_BYTES // (1024 * 1024)} MB]",
        )
        return note, ["too_large"]
    data = path.read_bytes()
    flags: list[str] = []
    sender: str | None = "file"
    sent_at = received_at
    attachments: tuple[Attachment, ...] = ()
    hidden: list[str] = []

    if suffix == ".eml":
        text, sender, date, more = _email(data)
        flags += [f for f in more if not f.startswith("hidden:")]
        hidden = [f[7:] for f in more if f.startswith("hidden:")]
        sent_at = date or received_at
    elif suffix in (".html", ".htm"):
        raw, flags = decode(data)
        text, hidden = read_html(raw)
        if hidden:
            flags.append("hidden_text")
        sender = "web page"
    elif suffix == ".pdf":
        from pypdf import PdfReader  # imported here: only PDFs need it

        try:
            reader = PdfReader(str(path))
            text = "\n".join((page.extract_text() or "") for page in reader.pages[:10])
        except Exception as error:  # a broken PDF is reported, not fatal
            text, flags = "", [f"unreadable_pdf: {type(error).__name__}"]
        attachments = (Attachment(path.name, AttachmentKind.DOCUMENT, True, str(path), path.name),)
    else:
        text, flags = decode(data)
        if suffix == ".json":
            try:
                json.loads(text)
            except json.JSONDecodeError as error:
                flags.append(f"broken_json: {error.msg} at line {error.lineno}")
        if suffix in (".vtt", ".srt"):
            text = "\n".join(
                line for line in text.splitlines()
                if line.strip() and "-->" not in line and not line.strip().isdigit() and line.strip() != "WEBVTT"
            )
        sender = {".txt": "transcript or note", ".md": "note", ".csv": "data file", ".json": "data file"}.get(suffix, "file")

    if len(text) > MAX_TEXT:
        text = text[:MAX_TEXT]
        flags.append("truncated_for_reading")
    digest = hashlib.sha256(data).hexdigest()[:16]
    message = Message(
        id=f"drop:{digest}",
        source=SOURCE,
        channel=channel or path.parent.name,
        sender=sender,
        sent_at=sent_at,
        text=f"[file: {path.name}]\n{text}",
        attachments=attachments,
    )
    return message, flags + [f"hidden_text_content:{h[:300]}" for h in hidden]


_TURN = re.compile(r"^\s*(?:\[(\d{1,2}):(\d{2})(?::(\d{2}))?\]\s*)?(?:([A-Za-z][A-Za-z0-9_ .'-]{0,40}):\s+|(\[.+\]))(.*)$")


def split_turns(message: Message, flags: list[str]) -> list[tuple[Message, list[str]]]:
    """A transcript becomes one message per speaker turn, so each person's claim is its own.

    Applies to text files where at least three lines look like "[00:02:10] SPEAKER: words"
    or "SPEAKER: words". Lines before the first turn stay as a header message.
    """
    lines = message.text.splitlines()
    turns = [(i, _TURN.match(line)) for i, line in enumerate(lines)]
    # A bracketed line is a caption only with a timestamp; "[file: x.txt]" is not a turn.
    matched = [(i, m) for i, m in turns if m and (m.group(4) or (m.group(5) and m.group(2)))]
    # Only real conversations: timestamped turns, or at least two speakers who each speak
    # twice. A bill's one-off "From:", "To:" and "Total:" lines are not a transcript.
    speakers = [m.group(4).strip() for _, m in matched if m.group(4)]
    repeat_speakers = [s for s in set(speakers) if speakers.count(s) >= 2]
    timestamped = sum(1 for _, m in matched if m.group(2))
    if len(matched) < 3 or (timestamped < 3 and len(repeat_speakers) < 2):
        return [(message, flags)]
    out: list[tuple[Message, list[str]]] = []
    first = matched[0][0]
    header = "\n".join(lines[:first]).strip()
    if header:
        out.append((Message(f"{message.id}:0", message.source, message.channel, "file header", message.sent_at, header), flags))
    for n, (_, match) in enumerate(matched, start=1):
        seconds = int(match.group(1) or 0) * 3600 + int(match.group(2) or 0) * 60 + int(match.group(3) or 0) if match.group(2) else n
        speaker = (match.group(4) or "caption").strip()
        words = (match.group(5) or "") + (match.group(6) or "")
        out.append((
            Message(
                f"{message.id}:{n}",
                message.source,
                message.channel,
                speaker,
                message.sent_at + timedelta(seconds=seconds),
                words.strip(),
            ),
            flags,
        ))
    return out


def read_folder(folder: Path, *, received_at: datetime) -> list[tuple[Message, list[str]]]:
    """Every supported file under a folder, in name order. Transcripts are split into turns."""
    results = []
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        read = read_file(path, received_at=received_at)
        if read is None:
            continue
        if path.suffix.lower() in (".txt", ".vtt", ".srt"):
            results.extend(split_turns(*read))
        else:
            results.append(read)
    return results
