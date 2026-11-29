"""The journey harness: one student journey through the real live path, end to end.

`run_live` runs exactly as it does for the student. Only the two outside services are fake,
at their network edge:
- **Telegram** serves the journey's posts one at a time (text, files and photos), waits for
  Homing to act on each, then sends /stop. Everything the bot sends is captured.
- **The model** answers by content: for a sort, it reads each message and gives the label the
  journey says a good sorter would. The real model's sorting is checked separately.

See docs/11-student-journeys.md for the journeys and why they're run this way.
"""

from __future__ import annotations

import asyncio
import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

import httpx

from homing.agent.live import run_live
from homing.agent.messages import to_plain
from homing.audit.trace import read_trace
from homing.config import load_settings
from homing.store.repo import Store

STUDENT = "42"
LAGOS = ZoneInfo("Africa/Lagos")
GROUPS = {"Class Chat": -1001, "CSC 505 Announcements": -1002, "CSC 515 Group": -1003}
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
REP, TOLU, FEMI, KEMI = "Ada Okafor", "Tolu Martins", "Femi Bello", "Kemi Ade"
COURSES = ["CSC 505", "CPE 517", "CSC 515", "TPD 501"]
# Lines no student message may ever contain: untrue promises, model internals, jargon.
FORBIDDEN = ["calendar", "try again", " steps", "weight", "nothing checked", "planner", "notebook"]


def day_name(days_from_now: int) -> str:
    return WEEKDAYS[(datetime.now(LAGOS) + timedelta(days=days_from_now)).weekday()]


def the_class() -> dict:
    """The test class: a rep, an official group, a trusted classmate, and a timetable around now."""
    return {
        "reps": [REP],
        "official_channels": ["CSC 505 Announcements"],
        "trusted": [KEMI],
        "courses": COURSES,
        "timetable": [
            {"day": day_name(1), "start": "10:00", "end": "12:00", "course": "CSC 505", "venue": "HSLT B"},
            {"day": day_name(1), "start": "08:00", "end": "10:00", "course": "CPE 517", "venue": "Lab 2"},
            {"day": day_name(4), "start": "11:00", "end": "13:00", "course": "TPD 501", "venue": "Hall A"},
            {"day": day_name(3), "start": "14:00", "end": "16:00", "course": "CSC 515", "venue": "LT 1"},
        ],
    }


@dataclass
class Post:
    """One thing that happens: a group post (text, a file or a photo), or a private message from the student."""
    sender: str
    text: str
    group: str = "Class Chat"
    file: tuple[str, bytes] | None = None
    photo: bytes | None = None
    student: bool = False
    wait: float = 3.0  # seconds Homing gets to act on it before the next post
    reply_to: int | None = None  # sent as a reply to this earlier post (1 = the journey's first post)


@dataclass
class Label:
    """What a good sorter says about a message."""
    kind: str
    course: str = ""
    quote: str = ""
    due_text: str = ""
    basis: str = "unknown"
    direction: str = "neutral"


@dataclass
class Result:
    sent: list[str] = field(default_factory=list)  # every message to the student, as plain text
    files: list[str] = field(default_factory=list)  # every file sent to the student
    others: list[str] = field(default_factory=list)  # anything sent to anyone else: must stay empty
    trace: list[dict] = field(default_factory=list)
    status: str = ""
    error: str = ""
    home: Path | None = None

    def find(self, start: str) -> str | None:
        return next((text for text in self.sent if text.startswith(start)), None)

    def all_with(self, part: str) -> list[str]:
        return [text for text in self.sent if part in text]


@dataclass
class Journey:
    id: str
    title: str
    priority: str  # Must, Should
    posts: list[Post]
    labels: dict[str, Label]
    check: Callable[[Result], list[str]]  # the problems found; empty means it passed
    setup: Callable[[Store, Path], None] | None = None
    planner: list[dict] = field(default_factory=list)
    works: dict[str, str] = field(default_factory=dict)  # for the work check: words -> "question", "brief"…
    photo: tuple[str, str] = ("no_text", "")  # what the model reads on any photo: (kind, text)
    asks: dict[str, tuple[str, str]] = field(default_factory=dict)  # question words -> (answer, a word in the facts)
    run: Callable[["Journey", Path], "asyncio.Future"] | None = None  # a journey that needs its own runner


# The fake model

def act(tool: str, **fields) -> dict:
    action = {"tool": tool, "query": "", "material_id": 0, "pages": [], "message_id": "", "note_kind": "none",
              "text": "", "quote": "", "due_text": "", "direction": "neutral"}
    action.update(fields)
    return {"plan": ["find what the student needs"], "thought": "next", "action": action}


_MESSAGE = re.compile(r'<message n="(\d+)"[^>]*>\n(.*?)\n</message>', re.S)


class FakeModel:
    def __init__(self, labels: dict[str, Label], planner: list[dict], works: dict[str, str] | None = None,
                 photo: tuple[str, str] = ("no_text", ""), asks: dict[str, tuple[str, str]] | None = None) -> None:
        self.labels = sorted(labels.items(), key=lambda item: -len(item[0]))  # longest match wins
        self.planner = list(planner)
        self.works = sorted((works or {}).items(), key=lambda item: -len(item[0]))
        self.photo = photo
        self.asks = asks or {}
        self.calls: list[str] = []

    @staticmethod
    def _reply(answer: dict) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(answer)}}],
                                         "usage": {"prompt_tokens": 50, "completion_tokens": 20}})

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        name = body["response_format"]["json_schema"]["name"]
        self.calls.append(name)
        text = "\n".join(m["content"] if isinstance(m["content"], str) else json.dumps(m["content"])
                         for m in body["messages"])
        if name == "sort_batch":
            items = []
            for n, said in _MESSAGE.findall(text):
                key, label = next(((k, v) for k, v in self.labels if k in said), ("", Label("noise")))
                items.append({"n": int(n), "kind": label.kind, "course": label.course,
                              "quote": label.quote or key, "due_text": label.due_text, "basis": label.basis,
                              "direction": label.direction})
            return self._reply({"items": items})
        if name == "case_step":
            return self._reply(self.planner.pop(0) if self.planner else act("give_up", text="nothing to go on"))
        if name == "file_notes":
            return self._reply({"kind": "other", "topics": [], "key_terms": [], "stressed": []})
        if name == "work_check":
            said = re.search(r"<message>\n(.*?)\n</message>", text, re.S)
            said = said.group(1) if said else ""
            key, part = next(((k, v) for k, v in self.works if k in said), ("", ""))
            if key:
                return self._reply({"verdict": "the_work", "part": part, "quote": key})
            return self._reply({"verdict": "unrelated", "part": "none", "quote": ""})
        if name == "photo_text":
            return self._reply({"kind": self.photo[0], "text": self.photo[1]})
        if name == "ask_answer":
            question = re.search(r"<question>\n(.*?)\n</question>", text, re.S)
            question = question.group(1) if question else ""
            for words, (answer, keyword) in self.asks.items():
                if words.lower() in question.lower():
                    ids = [m.group(1) for m in re.finditer(r"^\[(F\d+)\] (.*)$", text, re.M)
                           if keyword.lower() in m.group(2).lower()][:2]
                    return self._reply({"found": bool(ids), "answer": answer if ids else "", "facts": ids})
            return self._reply({"found": False, "answer": "", "facts": []})
        return httpx.Response(400, json={"error": f"unexpected request {name}"})


# The fake Telegram

class FakeTelegram:
    def __init__(self, posts: list[Post]) -> None:
        self.posts = list(posts)
        self.result = Result()
        self.files: dict[str, bytes] = {}
        self.update_id = 0
        self.next_at = 0.0
        self.stop_sent = False

    def _update(self, post: Post) -> dict:
        self.update_id += 1
        first, _, last = post.sender.partition(" ")
        if post.student:
            chat = {"id": int(STUDENT), "type": "private"}
            sender = {"id": int(STUDENT), "first_name": "Student"}
        else:
            chat = {"id": GROUPS[post.group], "type": "supergroup", "title": post.group}
            sender = {"id": 100 + abs(hash(post.sender)) % 900, "first_name": first, "last_name": last or None}
        message = {"message_id": self.update_id, "date": int(time.time()), "chat": chat, "from": sender}
        if post.reply_to:
            message["reply_to_message"] = {"message_id": post.reply_to, "chat": chat, "date": int(time.time())}
        if post.file:
            name, data = post.file
            file_id = f"F{self.update_id}"
            self.files[file_id] = data
            message["document"] = {"file_id": file_id, "file_unique_id": f"U{self.update_id}", "file_name": name,
                                   "file_size": len(data)}
            message["caption"] = post.text
        elif post.photo:
            file_id = f"P{self.update_id}"
            self.files[file_id] = post.photo
            message["photo"] = [{"file_id": file_id, "file_unique_id": f"Q{self.update_id}", "file_size": len(post.photo),
                                 "width": 800, "height": 600}]
            message["caption"] = post.text
        else:
            message["text"] = post.text
        return {"update_id": self.update_id, "message": message}

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if "/file/bot" in path:
            return httpx.Response(200, content=self.files[path.rsplit("/", 1)[-1]])
        method = path.rsplit("/", 1)[-1]
        if method == "getUpdates":
            now = time.monotonic()
            if self.posts and now >= self.next_at:
                post = self.posts.pop(0)
                self.next_at = now + post.wait
                return self._ok([self._update(post)])
            if not self.posts and now >= self.next_at and not self.stop_sent:
                self.stop_sent = True
                return self._ok([self._update(Post("Student", "/stop", student=True))])
            await asyncio.sleep(0.2)
            return self._ok([])
        if method == "getFile":
            file_id = json.loads(request.content)["file_id"]
            return self._ok({"file_id": file_id, "file_path": file_id, "file_size": len(self.files[file_id])})
        if method == "sendMessage":
            sent = json.loads(request.content)
            (self.result.sent if str(sent["chat_id"]) == STUDENT else self.result.others).append(to_plain(sent["text"]))
            return self._ok({"message_id": len(self.result.sent) + 1000})
        if method == "sendDocument":
            body = request.content.decode("utf-8", "replace") if isinstance(request.content, bytes) else ""
            name = re.search(r'filename="([^"]+)"', body)
            chat = re.search(r'name="chat_id"\r\n\r\n([^\r]+)', body)
            target = self.result.files if chat and chat.group(1) == STUDENT else self.result.others
            target.append(name.group(1) if name else "?")
            return self._ok({"message_id": 9999})
        return self._ok({})

    @staticmethod
    def _ok(result) -> httpx.Response:
        return httpx.Response(200, json={"ok": True, "result": result})


def settings_for(home: Path, **extra: str):
    environ = {"HOMING_HOME": str(home), "TELEGRAM_BOT_TOKEN": "t", "HOMING_STUDENT_TELEGRAM_ID": STUDENT,
               "MODEL_API_KEY": "k", "HOMING_TIMEZONE": "Africa/Lagos", **extra}
    return load_settings(None, environ=environ)


def prepare(journey: Journey, home: Path) -> None:
    store = Store.open(home / "homing.db")
    for key, value in the_class().items():
        store.set_profile(key, value, sure=True)
    if journey.setup is not None:
        journey.setup(store, home)
    store.close()


async def run_journey(journey: Journey, home: Path) -> Result:
    prepare(journey, home)
    telegram = FakeTelegram(journey.posts)
    model = FakeModel(journey.labels, journey.planner, journey.works, journey.photo, journey.asks)
    budget = sum(post.wait for post in journey.posts) + 60
    try:
        outcome = await asyncio.wait_for(run_live(
            settings_for(home), telegram_transport=httpx.MockTransport(telegram),
            model_transport=httpx.MockTransport(model), poll_timeout=0, idle_flush_s=0.2, briefs=False,
        ), timeout=budget)
        telegram.result.status = outcome.status
        telegram.result.trace = read_trace(outcome.trace_path)
    except Exception as error:  # noqa: BLE001 - a crash is a failed journey, reported, not raised
        telegram.result.error = f"{type(error).__name__}: {error}"[:300]
    telegram.result.home = home
    return telegram.result


def basics(result: Result) -> list[str]:
    """The pass marks every journey shares: it ran, it stopped cleanly, nobody else was messaged,
    and no student message says anything untrue or full of jargon."""
    problems = []
    if result.error:
        problems.append(f"the run crashed: {result.error}")
    elif result.status != "stopped":
        problems.append(f"the run ended '{result.status}', not stopped by /stop")
    if result.others:
        problems.append(f"messaged someone other than the student: {result.others[:1]}")
    for text in result.sent:
        lower = text.lower()
        for phrase in FORBIDDEN:
            if phrase in lower:
                problems.append(f"says '{phrase.strip()}': {text.splitlines()[0][:80]}")
    return problems
