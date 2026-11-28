"""Who's who: the class reps, and the classmates the student trusts on dates.

Names as the student types them rarely match how a phone saved a contact: "kemi" should
find "Kemi O. 🔥", and "daniel" shouldn't find "Danielle". So a name matches a sender
when it appears in the sender's name as whole words, ignoring case, emoji and
punctuation.

Reps count as an official voice (verify/evidence.py). Trusted classmates are the
student's own choice, made once in setup: their claims get a little extra weight,
never the standing of a rep, and a message always says who's trusted.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass


def _key(name: str | None) -> str:
    text = unicodedata.normalize("NFKC", name or "").casefold()
    words = re.findall(r"[^\W_]+", text)
    return " ".join(words)


def _digits(text: str | None) -> str:
    return re.sub(r"\D", "", text or "")


def named(sender: str | None, names: Iterable[str]) -> bool:
    """Is this sender one of these people? Whole words only: 'ade' finds 'Ade Bello', not 'Adeola'.

    Phone numbers (how an export shows someone who isn't a saved contact) match on their
    last 10 digits, so '+234 812 345 6789' and '08123456789' are the same person.
    """
    who = _key(sender)
    if not who:
        return False
    for name in names:
        key = _key(name)
        if len(_digits(name)) >= 7 and len(_digits(sender)) >= 7:
            if _digits(name)[-10:] == _digits(sender)[-10:]:
                return True
            continue
        if key and (who == key or re.search(rf"(?<![^\W_]){re.escape(key)}(?![^\W_])", who)):
            return True
    return False


@dataclass(frozen=True)
class People:
    reps: tuple[str, ...] = ()
    trusted: tuple[str, ...] = ()

    @classmethod
    def of(cls, reps: Iterable[str] | None = (), trusted: Iterable[str] | None = ()) -> People:
        return cls(tuple(reps or ()), tuple(trusted or ()))

    def is_rep(self, sender: str | None) -> bool:
        return named(sender, self.reps)

    def is_trusted(self, sender: str | None) -> bool:
        """Trusted, and not a rep: a rep already has more standing than trust adds."""
        return not self.is_rep(sender) and named(sender, self.trusted)

    def tag(self, sender: str | None) -> str:
        """' (rep)', ' (trusted)' or ''."""
        if self.is_rep(sender):
            return " (rep)"
        return " (trusted)" if self.is_trusted(sender) else ""
