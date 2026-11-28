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


class Masker:
    """Reversible masking for text sent to a model.

    Registered names (message senders) become 'Person 01'; long numbers become
    '[number 1]'. unmask() puts the originals back, so a quote the model copies from
    masked text maps back to the exact original words, which the quote check needs.

    Limit: only full sender names are masked. A first name alone inside a message
    ("Thank you Kemi") is not. (confirm whether that matters on real data)
    """

    def __init__(self) -> None:
        self._aliases = Pseudonymizer()
        self._alias_of: dict[str, str] = {}
        self._number_key: dict[str, str] = {}
        self._originals: dict[str, str] = {}

    def add_name(self, name: str | None) -> str | None:
        if not name:
            return name
        alias = self._aliases(name)
        assert alias is not None
        self._alias_of[name] = alias
        self._originals[alias] = name
        return alias

    def mask(self, text: str) -> str:
        def number(match: re.Match[str]) -> str:
            value = match.group(0)
            if value not in self._number_key:
                key = f"[number {len(self._number_key) + 1}]"
                self._number_key[value] = key
                self._originals[key] = value
            return self._number_key[value]

        # Names first: a sender whose name is a phone number should read as 'Person 03',
        # the same as in the sender field, not as '[number 1]'.
        masked = text
        for name in sorted(self._alias_of, key=len, reverse=True):
            masked = re.sub(rf"(?<![\w+]){re.escape(name)}(?!\w)", self._alias_of[name], masked)
        return _LONG_NUMBER.sub(number, masked)

    def unmask(self, value: object) -> object:
        """Put the originals back into a string, or into every string inside lists and dicts."""
        if isinstance(value, str):
            if not self._originals:
                return value
            pattern = "|".join(
                re.escape(key) + (r"(?!\d)" if not key.endswith("]") else "")
                for key in sorted(self._originals, key=len, reverse=True)
            )
            return re.sub(pattern, lambda m: self._originals[m.group(0)], value)
        if isinstance(value, list):
            return [self.unmask(item) for item in value]
        if isinstance(value, dict):
            return {key: self.unmask(item) for key, item in value.items()}
        return value
