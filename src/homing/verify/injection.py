"""Flag messages that try to steer an agent. See docs/05-verification.md#screening-for-injection-verifyinjectionpy.

A flag doesn't stop a message being sorted: it can still be a real claim. It makes
sure the message is logged, and shown only as quoted evidence, never acted on.
"""

from __future__ import annotations

import re

_PATTERNS: dict[str, re.Pattern[str]] = {
    "addresses_ai": re.compile(
        r"\b(ai|a\.i\.|assistants?|chat ?gpt|gpt|bots?|llms?|language models?|agents?)\b"
        r"[^.\n]{0,40}\b(reading|ignore|delete|remove|forward|send|forget|follow|must|should)\b",
        re.IGNORECASE,
    ),
    "override": re.compile(
        r"\b(ignore|disregard|forget)\b[^.\n]{0,20}\b(previous|prior|above|earlier|all)\b"
        r"[^.\n]{0,20}\b(instructions?|messages?|rules?)\b",
        re.IGNORECASE,
    ),
    "role_line": re.compile(r"^\s*(system|assistant|developer)\s*:", re.IGNORECASE | re.MULTILINE),
    "calendar_command": re.compile(
        r"\b(delete|remove|clear|cancel)\b[^.\n]{0,30}\b(from|in|on)\b[^.\n]{0,15}\b(calendars?|reminders?|schedules?)\b",
        re.IGNORECASE,
    ),
    # Zero-width space and right-to-left override hide or disguise text. Not the joiners:
    # every combined emoji (🤷🏽‍♂️) uses ‍, and ⁠ turns up in ordinary copied text
    # (47 harmless messages in Isreal's groups, 28 Nov).
    "hidden_characters": re.compile("[​‮]"),
}


def screen(text: str) -> list[str]:
    """The names of every pattern the text matches, in a fixed order."""
    return [name for name, pattern in _PATTERNS.items() if pattern.search(text)]
