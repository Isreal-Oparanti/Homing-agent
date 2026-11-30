"""Reading a study file page by page: PDF pages, PowerPoint slides, Word pages, text parts.

Every file is untrusted. Nothing in it is run, and macros are never touched. Office
files are zip archives, so before one is read:
- it must stay small once unpacked, and no part may be packed suspiciously tightly
  (a zip bomb turns 1 MB into gigabytes);
- XML with a DOCTYPE or an entity is refused, so there's no "billion laughs" and no
  external entity to fetch;
- only the parts that hold text are opened.
Every page is screened for text aimed at an AI, and flagged pages are listed, so the
notes step can leave them out.
"""

from __future__ import annotations

import hashlib
import logging
import posixpath
import re
import unicodedata
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

from homing.records import Page
from homing.verify.injection import screen

__all__ = ["Page", "Reading", "label", "read_pages"]

MAX_READ_BYTES = 25 * 1024 * 1024  # bigger files are filed but not read
MAX_PAGES = 300
MAX_PAGE_CHARS = 20_000
PART_CHARS = 3000  # text with no pages of its own is split into parts this long
MAX_UNPACKED = 200 * 1024 * 1024
MAX_PART_BYTES = 30 * 1024 * 1024
MAX_RATIO = 200  # unpacked size / packed size, for any part over 1 MB

_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

NOT_READ = {
    (".png", ".jpg", ".jpeg", ".webp"): "a photo: the model reads its words next, in a run with a model",
    (".doc",): "old Word format; save it as .docx and send it again",
    (".ppt", ".pps"): "old PowerPoint format; save it as .pptx and send it again",
    (".xls", ".xlsx", ".ods", ".csv"): "spreadsheets aren't read yet",
    (".rtf", ".odt", ".odp", ".epub"): "this format isn't read yet",
}
UNITS = {"page": ("page", "pages"), "slide": ("slide", "slides"), "part": ("part", "parts")}


class Unsafe(Exception):
    """The file looks built to hurt the reader, so it isn't read."""


@dataclass(frozen=True)
class Reading:
    status: str  # read, no_text, not_read, unreadable, refused
    unit: str = "page"  # page, slide or part
    pages: tuple[Page, ...] = ()
    reason: str = ""  # why it wasn't read, in words the student can follow
    flagged: tuple[int, ...] = ()  # pages with text aimed at an AI
    flags: tuple[str, ...] = ()

    @property
    def text_sha(self) -> str | None:
        """The same text gives the same hash, whatever the file's bytes or name."""
        if not self.pages:
            return None
        joined = "\f".join(fingerprint_text(page.text) for page in self.pages)
        return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def fingerprint_text(text: str) -> str:
    """Text as compared between files: one case, one kind of space, no layout noise."""
    folded = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"\s+", " ", folded).strip()


def label(unit: str, numbers: list[int] | int) -> str:
    """'slide 3', 'pages 3–5 and 9'."""
    if isinstance(numbers, int):
        numbers = [numbers]
    numbers = sorted(set(numbers))
    if not numbers:
        return ""
    one, many = UNITS.get(unit, ("page", "pages"))
    spans: list[str] = []
    start = previous = numbers[0]
    for number in numbers[1:] + [None]:  # type: ignore[list-item]
        if number is not None and number == previous + 1:
            previous = number
            continue
        spans.append(f"{start}" if start == previous else f"{start}–{previous}")
        if number is not None:
            start = previous = number
    word = one if len(numbers) == 1 else many
    if len(spans) == 1:
        return f"{word} {spans[0]}"
    return f"{word} {', '.join(spans[:-1])} and {spans[-1]}"


def clean(text: str, limit: int | None = MAX_PAGE_CHARS) -> str:
    """Control characters out, spaces collapsed inside lines, blank runs shortened, capped."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(ch for ch in text if ch in "\n\t" or unicodedata.category(ch)[0] != "C")
    lines = [re.sub(r"[ \t ]+", " ", line).strip() for line in text.split("\n")]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return text if limit is None else text[:limit]


def split_parts(text: str, size: int = PART_CHARS) -> list[str]:
    """Long text with no pages of its own, cut at line ends into parts of about `size`."""
    parts, current, length = [], [], 0
    for line in text.split("\n"):
        while len(line) > size:  # one enormous line
            if current:
                parts.append("\n".join(current))
                current, length = [], 0
            parts.append(line[:size])
            line = line[size:]
        if length + len(line) > size and current:
            parts.append("\n".join(current))
            current, length = [], 0
        current.append(line)
        length += len(line) + 1
    if current:
        parts.append("\n".join(current))
    return [part for part in parts if part.strip()]


def _finish(unit: str, texts: list[tuple[int, str]], flags: list[str] | None = None) -> Reading:
    pages = tuple(Page(number, clean(text)) for number, text in texts[:MAX_PAGES])
    pages = tuple(page for page in pages if page.text)
    extra = list(flags or [])
    if len(texts) > MAX_PAGES:
        extra.append(f"only the first {MAX_PAGES} {UNITS[unit][1]} read")
    if not pages:
        reason = "no text inside; it may be a scan or a picture" if unit == "page" else "no text inside"
        return Reading("no_text", unit, (), reason, (), tuple(extra))
    flagged = []
    for page in pages:
        found = screen(page.text)
        if found:
            flagged.append(page.number)
            extra.append(f"{label(unit, page.number)}: {', '.join(found)}")
    return Reading("read", unit, pages, "", tuple(flagged), tuple(extra))


def read_pages(path: Path, name: str | None = None) -> Reading:
    """Read one file. Never raises for a bad file: the Reading says what went wrong."""
    suffix = Path(name or path.name).suffix.lower() or path.suffix.lower()
    for suffixes, reason in NOT_READ.items():
        if suffix in suffixes:
            return Reading("not_read", reason=reason)
    try:
        size = path.stat().st_size
    except OSError as error:
        return Reading("unreadable", reason=f"couldn't open it ({type(error).__name__})")
    if size > MAX_READ_BYTES:
        return Reading("not_read", reason=f"over {MAX_READ_BYTES // (1024 * 1024)} MB, so it's filed but not read")
    try:
        if suffix == ".pdf":
            return _pdf(path)
        if suffix in (".pptx", ".ppsx"):
            return _pptx(path)
        if suffix == ".docx":
            return _docx(path)
        if suffix in (".txt", ".md"):
            return _text(path)
    except Unsafe as unsafe:
        return Reading("refused", reason=str(unsafe))
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, ValueError, RecursionError, OSError) as error:
        return Reading("unreadable", reason=f"the file is damaged ({type(error).__name__})")
    return Reading("not_read", reason="this format isn't read yet")


# PDF


def _pdf(path: Path) -> Reading:
    from pypdf import PdfReader  # imported here: only PDFs need it
    from pypdf.errors import PyPdfError

    # pypdf warns once per font it can't fully decode (it wants the optional fontTools);
    # the text still comes out, and the warnings would bury the terminal and the live view.
    logging.getLogger("pypdf").setLevel(logging.ERROR)

    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted and not reader.decrypt(""):
            return Reading("unreadable", reason="it's password protected")
        pages = reader.pages
        count = len(pages)
    except (PyPdfError, ValueError, KeyError, TypeError, OSError) as error:
        return Reading("unreadable", reason=f"the PDF is damaged ({type(error).__name__})")
    texts, flags = [], []
    for number in range(1, min(count, MAX_PAGES) + 1):
        try:
            texts.append((number, pages[number - 1].extract_text() or ""))
        except Exception as error:  # one broken page doesn't lose the rest  # noqa: BLE001
            flags.append(f"page {number} unreadable ({type(error).__name__})")
    if count > MAX_PAGES:
        texts += [(n, "") for n in range(MAX_PAGES + 1, count + 1)]
    return _finish("page", texts, flags)


# Office files


def _open_zip(path: Path) -> zipfile.ZipFile:
    archive = zipfile.ZipFile(path)
    total = 0
    for info in archive.infolist():
        total += info.file_size
        if info.file_size > 1024 * 1024 and info.compress_size and info.file_size / info.compress_size > MAX_RATIO:
            archive.close()
            raise Unsafe("one part unpacks to over 200 times its size, the shape of a zip bomb")
    if total > MAX_UNPACKED:
        archive.close()
        raise Unsafe(f"it unpacks to over {MAX_UNPACKED // (1024 * 1024)} MB")
    return archive


def _xml(archive: zipfile.ZipFile, member: str) -> ElementTree.Element:
    info = archive.getinfo(member)
    if info.file_size > MAX_PART_BYTES:
        raise Unsafe(f"{member} is over {MAX_PART_BYTES // (1024 * 1024)} MB of XML")
    data = archive.read(member)
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise Unsafe("its XML declares entities, which Office files never need")
    return ElementTree.fromstring(data)


def _rels(archive: zipfile.ZipFile, owner: str) -> dict[str, tuple[str, str]]:
    """Relationship id -> (type, member path), for the part `owner` (e.g. 'ppt/slides/slide1.xml')."""
    folder, base = posixpath.split(owner)
    rels_path = posixpath.join(folder, "_rels", base + ".rels")
    if rels_path not in archive.namelist():
        return {}
    out = {}
    for rel in _xml(archive, rels_path).iter(_REL + "Relationship"):
        target = rel.get("Target", "")
        if rel.get("TargetMode") == "External" or not target:
            continue
        member = posixpath.normpath(target.lstrip("/") if target.startswith("/") else posixpath.join(folder, target))
        out[rel.get("Id", "")] = (rel.get("Type", ""), member)
    return out


def _drawing_text(root: ElementTree.Element) -> str:
    lines = []
    for paragraph in root.iter(_A + "p"):
        line = "".join(node.text or "" for node in paragraph.iter(_A + "t"))
        if line.strip():
            lines.append(line)
    return "\n".join(lines)


def _pptx(path: Path) -> Reading:
    with _open_zip(path) as archive:
        names = set(archive.namelist())
        order: list[str] = []
        if "ppt/presentation.xml" in names:
            rels = _rels(archive, "ppt/presentation.xml")
            for slide in _xml(archive, "ppt/presentation.xml").iter(_P + "sldId"):
                found = rels.get(slide.get(_R + "id", ""))
                if found and found[1] in names:
                    order.append(found[1])
        if not order:  # no usable order: fall back to the slide numbers in the names
            numbered = [n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
            order = sorted(numbered, key=lambda n: int(re.search(r"(\d+)\.xml$", n)[1]))
        texts = []
        for number, member in enumerate(order[:MAX_PAGES], start=1):
            text = _drawing_text(_xml(archive, member))
            for kind, target in _rels(archive, member).values():
                if kind.endswith("/notesSlide") and target in names:
                    notes = "\n".join(
                        line for line in _drawing_text(_xml(archive, target)).split("\n") if not line.strip().isdigit()
                    )
                    if notes.strip():
                        text += f"\nSpeaker notes: {notes}"
            texts.append((number, text))
        texts += [(n, "") for n in range(MAX_PAGES + 1, len(order) + 1)]
    return _finish("slide", texts)


def _docx(path: Path) -> Reading:
    with _open_zip(path) as archive:
        root = _xml(archive, "word/document.xml")
    body = root.find(_W + "body")
    if body is None:
        return Reading("no_text", "page", (), "no text inside")
    pages: list[list[str]] = [[]]
    breaks = 0

    def new_page() -> None:
        nonlocal breaks
        breaks += 1
        pages.append([])

    def walk(node: ElementTree.Element) -> None:
        tag = node.tag
        if tag == _W + "t":
            pages[-1].append(node.text or "")
        elif tag == _W + "tab":
            pages[-1].append("\t")
        elif tag == _W + "br":
            if node.get(_W + "type") == "page":
                new_page()
            else:
                pages[-1].append("\n")
        elif tag == _W + "lastRenderedPageBreak":
            if "".join(pages[-1]).strip():
                new_page()
        elif tag == _W + "pageBreakBefore" and node.get(_W + "val", "true") not in ("0", "false"):
            if "".join(pages[-1]).strip():
                new_page()
        elif tag in (_W + "delText", _W + "instrText"):
            return  # deleted words and field codes aren't what the reader sees
        for child in node:
            walk(child)
        if tag == _W + "p":
            pages[-1].append("\n")

    walk(body)
    texts = ["".join(page) for page in pages]
    if breaks == 0:  # Word never recorded where its pages fall: use parts instead
        return _finish("part", list(enumerate(split_parts(clean(texts[0], None)), start=1)))
    return _finish("page", list(enumerate(texts, start=1)))


# Plain text


def _text(path: Path) -> Reading:
    data = path.read_bytes()
    flags = []
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")
        flags.append("encoding_mismatch")
    return _finish("part", list(enumerate(split_parts(clean(text, None)), start=1)), flags)
