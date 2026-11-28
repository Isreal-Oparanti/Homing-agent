"""A tiny writer for plain-text PDFs: the made-up class's handouts, and test files.

No dependency, one font (Helvetica), one text block per page. Characters outside
Latin-1 become '?'. It exists so the demo and the tests use real PDFs that pypdf reads
the same way it reads a lecturer's.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

LINES_PER_PAGE = 52
WRAP = 92


_PLAIN = str.maketrans({"–": "-", "—": "-", "‘": "'", "’": "'", "“": '"', "”": '"', "•": "*", "…": "...",
                        "→": "->", "✅": "", "⚠": "!", "️": ""})


def paginate(text: str) -> list[str]:
    """Long text as pages: wrapped at WRAP characters, LINES_PER_PAGE lines a page."""
    lines: list[str] = []
    for raw in text.split("\n"):
        lines += textwrap.wrap(raw, WRAP, subsequent_indent="  " if raw.startswith(("- ", "* ")) else "") or [""]
    return ["\n".join(lines[i : i + LINES_PER_PAGE]) for i in range(0, len(lines), LINES_PER_PAGE)] or [""]


def _escape(line: str) -> bytes:
    safe = line.translate(_PLAIN).encode("latin-1", errors="replace").decode("latin-1")
    safe = safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return safe.encode("latin-1")


def _content(text: str) -> bytes:
    lines: list[str] = []
    for raw in text.split("\n"):
        lines += textwrap.wrap(raw, WRAP) or [""]
    body = [b"BT", b"/F1 11 Tf", b"14 TL", b"56 790 Td"]
    for number, line in enumerate(lines[:LINES_PER_PAGE]):
        if number:
            body.append(b"T*")
        body.append(b"(" + _escape(line) + b") Tj")
    body.append(b"ET")
    return b"\n".join(body)


def write_pdf(path: Path, pages: list[str]) -> Path:
    """Write `pages` (one string per page) as a PDF at `path`."""
    count = len(pages)
    page_ids = [4 + 2 * i for i in range(count)]
    objects: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: b"<< /Type /Pages /Kids [" + b" ".join(f"{p} 0 R".encode() for p in page_ids) + b"] /Count "
        + str(count).encode() + b" >>",
        3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    }
    for index, text in enumerate(pages):
        page_id, content_id = page_ids[index], page_ids[index] + 1
        stream = _content(text)
        objects[page_id] = (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 3 0 R >> >> /Contents " + f"{content_id} 0 R".encode() + b" >>"
        )
        objects[content_id] = b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = {}
    for number in sorted(objects):
        offsets[number] = len(out)
        out += f"{number} 0 obj\n".encode() + objects[number] + b"\nendobj\n"
    xref = len(out)
    size = max(objects) + 1
    out += f"xref\n0 {size}\n".encode() + b"0000000000 65535 f \n"
    for number in range(1, size):
        out += f"{offsets[number]:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(out))
    return path
