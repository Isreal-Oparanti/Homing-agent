"""Is the quote really in the message? See docs/05-verification.md#quotes-verifyquotespy.

Returns the original words from the message, never the model's version of them.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from homing.records import Message

FUZZY_MIN_LENGTH = 12
FUZZY_MIN_SCORE = 0.92
_QUOTE_MARKS = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', " ": " "})


def message_lines(message: Message) -> str:
    """The text the model was shown: the message, then a line per attached file."""
    lines = [message.text] if message.text else []
    for attachment in message.attachments:
        if attachment.filename:
            lines.append(f"[{attachment.kind} attached: {attachment.display_name or attachment.filename}]")
        else:
            lines.append("[media left out of the export]")
    return "\n".join(lines)


def _normalise(text: str) -> tuple[str, list[int]]:
    """Lower case, one kind of quote mark, runs of spaces collapsed.

    Also returns, for each character of the result, its index in the original,
    so a match can be mapped back to the original words.
    """
    out: list[str] = []
    index: list[int] = []
    previous_space = True
    for i, char in enumerate(text.translate(_QUOTE_MARKS)):
        if char.isspace():
            if previous_space:
                continue
            out.append(" ")
            previous_space = True
        else:
            out.append(char.lower())
            previous_space = False
        index.append(i)
    while out and out[-1] == " ":
        out.pop()
        index.pop()
    return "".join(out), index


def find_quote(quote: str, message: Message) -> str | None:
    """The original words the quote points at, or None if they aren't in the message."""
    quote = quote.strip()
    if not quote:
        return None
    source = message_lines(message)
    norm_source, index = _normalise(source)
    norm_quote, _ = _normalise(quote)
    if not norm_quote:
        return None

    position = norm_source.find(norm_quote)
    if position >= 0:
        return source[index[position] : index[position + len(norm_quote) - 1] + 1]

    if len(norm_quote) < FUZZY_MIN_LENGTH or len(norm_source) < len(norm_quote) * 0.8:
        return None
    best_score, best_span = 0.0, None
    size = len(norm_quote)
    for width in {size, max(1, size - 2), size + 2}:
        for start in range(0, max(1, len(norm_source) - width + 1)):
            window = norm_source[start : start + width]
            if window[:1] != norm_quote[:1] and start:
                continue
            score = SequenceMatcher(None, norm_quote, window, autojunk=False).ratio()
            if score > best_score:
                best_score, best_span = score, (start, min(start + width, len(norm_source)))
    if best_span and best_score >= FUZZY_MIN_SCORE:
        start, end = best_span
        return source[index[start] : index[end - 1] + 1].strip()
    return None


def contains(text: str, words: str) -> bool:
    """Do these words appear in the text, ignoring case, spacing and quote marks?"""
    norm_words, _ = _normalise(words)
    norm_text, _ = _normalise(text)
    return bool(norm_words) and norm_words in norm_text


def mentions_course(text: str, course: str) -> bool:
    """Does the text name this course, as 'CSC 505', 'CSC505' or 'csc-505'?"""
    match = re.fullmatch(r"([A-Z]{3}) (\d{3})", course)
    if not match:
        return False
    return re.search(rf"\b{match[1]}\s*-?\s*{match[2]}\b", text, re.IGNORECASE) is not None or (
        re.search(rf"(?<!\d){match[2]}(?!\d)", text) is not None
    )
