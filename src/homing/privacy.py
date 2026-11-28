"""Mask people's names and numbers before anything leaves the student's machine.

Real class chats are other people's words. Model calls, traces, samples and anything
shown outside the student's own machine go through these helpers first.
"""

from __future__ import annotations

import re

# Phone numbers and other long digit runs (account numbers): ten or more characters
# of digits, spaces and dashes, with an optional +.
_LONG_NUMBER = re.compile(r"(?<![\w+])\+?\d[\d \-]{8,}\d(?!\w)")

# Matric and registration numbers: CSC/2021/167, MEE/2021/007, 2021/1234.
_MATRIC = re.compile(r"\b(?:[A-Z]{2,5}/)?(?:19|20)\d{2}/\d{2,5}\b")

# A run of capitalised words: "Bamigbola Olamide Dickson", "Eniola's".
_CAPITALISED_RUN = re.compile(r"(?:\b[A-Z][a-z]+(?:['’]s)?\b[ \t]*){2,}")
_WORD = re.compile(r"[A-Z][a-z]+(?:['’]s)?")

# Capitalised words that aren't names. A run is split at these, so
# "Owolabi Caleb Gbemiro Computer Science" masks the name but keeps the course.
_NOT_NAMES = set(
    """
    a an and the of for to in on at by with from or but if so as is are be this that these those
    i we you he she they it my our your his her their me us them
    monday tuesday wednesday thursday friday saturday sunday today tomorrow tonight morning
    afternoon evening night week weekend
    january february march april may june july august september october november december
    please kindly good dear hello hi hey thank thanks happy birthday congratulations welcome
    note notes notice important reminder update urgent attention all everyone guys class group
    computer science engineering electrical mechanical civil chemical department faculty
    university college school hall lecture lecturer theatre room lab laboratory library venue
    test exam exams assignment assignments project report quiz practical seminar tutorial course
    courses semester session level student students programme program orientation registration
    portal form forms fee fees payment logbook siwes it result results timetable
    dr prof mr mrs ms sir ma madam engr pastor rev hod dean vc dvc
    god jesus christ allah lord amen
    whatsapp telegram google drive classroom instagram official announcement announcements
    yes no okay ok sorry abeg oya omo una wetin dey
    """.split()
)


def mask_numbers(text: str) -> str:
    return _LONG_NUMBER.sub("[number]", text)


# Shapes of secrets that must never reach a trace, a log or an error message.
_SECRETS = re.compile(
    r"\bbot\d{6,12}:[A-Za-z0-9_-]{30,}"  # a Telegram bot token inside an API URL
    r"|\b\d{6,12}:[A-Za-z0-9_-]{30,}\b"  # a bare Telegram bot token
    r"|\bsk-[A-Za-z0-9_-]{16,}"  # OpenAI-style keys
    r"|\bLLM_\d{6,}_[A-Za-z0-9_-]{8,}"  # Meta API keys
    r"|\bgh[pousr]_[A-Za-z0-9]{20,}"  # GitHub tokens
    r"|\bAKIA[0-9A-Z]{16}\b"  # AWS keys
    r"|(?i:bearer)\s+[A-Za-z0-9._~+/=-]{16,}"  # Authorization headers
)


def redact_secrets(text: str) -> str:
    """Replace anything shaped like a key or token with [redacted]."""
    return _SECRETS.sub("[redacted]", text)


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

    - Registered names (message senders) become 'Person 01'.
    - Other runs of two or more capitalised words that look like names become '[name 1]'.
    - Matric numbers become '[id 1]', and phone and other long numbers '[number 1]'.

    unmask() puts every original back, so a quote the model copies from masked text
    maps back to the exact original words, which the quote check needs.

    Limits: a single first name on its own ("Thank you Kemi") isn't masked, and a
    lecturer's name after Dr or Prof is kept on purpose, because who said it is evidence.

    With name_runs=False (course files), only matric and long numbers are masked: a
    handout's headings ("Process Scheduling", "Round Robin") are capitalised terms, not
    people, and masking them would leave the model nothing to take notes on.
    """

    def __init__(self, *, name_runs: bool = True) -> None:
        self._name_runs = name_runs
        self._aliases = Pseudonymizer()
        self._alias_of: dict[str, str] = {}
        self._token_of: dict[tuple[str, str], str] = {}
        self._counts: dict[str, int] = {}
        self._originals: dict[str, str] = {}

    def add_name(self, name: str | None) -> str | None:
        if not name:
            return name
        alias = self._aliases(name)
        assert alias is not None
        self._alias_of[name] = alias
        self._originals[alias] = name
        return alias

    def _token(self, kind: str, value: str) -> str:
        key = (kind, value)
        if key not in self._token_of:
            self._counts[kind] = self._counts.get(kind, 0) + 1
            token = f"[{kind} {self._counts[kind]}]"
            self._token_of[key] = token
            self._originals[token] = value
        return self._token_of[key]

    def mask(self, text: str, *, name_runs: bool | None = None) -> str:
        """name_runs overrides the masker's own setting for this text: a case's prompt mixes
        chat messages (names masked) and file pages (headings kept), with one set of tokens."""
        runs = self._name_runs if name_runs is None else name_runs
        # 1. Senders, longest first. A sender whose name is a phone number reads
        #    'Person 03', the same as in the sender field.
        masked = text
        for name in sorted(self._alias_of, key=len, reverse=True):
            masked = re.sub(rf"(?<![\w+]){re.escape(name)}(?!\w)", self._alias_of[name], masked)
        # 2. Matric numbers, then other long numbers.
        masked = _MATRIC.sub(lambda m: self._token("id", m.group(0)), masked)
        masked = _LONG_NUMBER.sub(lambda m: self._token("number", m.group(0)), masked)
        # 3. Name-like runs of capitalised words.
        return _CAPITALISED_RUN.sub(self._mask_run, masked) if runs else masked

    def _mask_run(self, match: re.Match[str]) -> str:
        """Replace each stretch of two or more name-like words, by position, so spacing survives."""
        run = match.group(0)
        segments: list[list[re.Match[str]]] = [[]]
        for word in _WORD.finditer(run):
            base = re.sub(r"['’]s$", "", word.group(0)).lower()
            if base in _NOT_NAMES or word.group(0) == "Person":
                segments.append([])
            else:
                segments[-1].append(word)
        out, last = [], 0
        for segment in segments:
            if len(segment) < 2:
                continue
            start, end = segment[0].start(), segment[-1].end()
            out.append(run[last:start])
            out.append(self._token("name", run[start:end]))
            last = end
        out.append(run[last:])
        return "".join(out)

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
