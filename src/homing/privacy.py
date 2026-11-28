"""Mask people's names and numbers before anything leaves the student's machine.

Real class chats are other people's words. Traces, samples and anything shown
outside the student's own machine use these helpers first.
"""

from __future__ import annotations

import re

# Phone numbers and other long digit runs (matric numbers, account numbers):
# ten or more characters of digits, spaces and dashes, with an optional +.
_LONG_NUMBER = re.compile(r"(?<![\w+])\+?\d[\d \-]{8,}\d(?!\w)")


def mask_numbers(text: str) -> str:
    return _LONG_NUMBER.sub("[number]", text)


class Pseudonymizer:
    """Gives each name a stable stand-in: the first name seen is 'Person 01'."""

    def __init__(self, label: str = "Person") -> None:
        self._label = label
        self._aliases: dict[str, str] = {}

    def __call__(self, name: str | None) -> str | None:
        if name is None:
            return None
        if name not in self._aliases:
            self._aliases[name] = f"{self._label} {len(self._aliases) + 1:02d}"
        return self._aliases[name]
