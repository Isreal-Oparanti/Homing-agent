"""Sorting: the model labels a batch of consecutive messages. See docs/03-agent-loop.md#sorting.

The labels are proposals. verify/ checks each one before anything acts on it (slice S3).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import tzinfo
from pathlib import Path

from homing.llm.gateway import Answer, Gateway
from homing.llm.schemas import SORT_SCHEMA
from homing.privacy import Masker
from homing.records import Message

PROMPT = (Path(__file__).resolve().parent.parent / "llm" / "prompts" / "sort.md").read_text(
    encoding="utf-8"
)
BATCH_SIZE = 20
_COURSE = re.compile(r"\b([A-Za-z]{3})\s*-?\s*(\d{3})\b")


@dataclass(frozen=True)
class Sorting:
    message_id: str
    kind: str
    course: str
    quote: str
    due_text: str
    basis: str
    direction: str
    model: str
    missing: bool = False


def normalize_course(text: str) -> str:
    """'csc505', 'CSC-505' or 'CSC 505' -> 'CSC 505'. Anything else -> ''."""
    match = _COURSE.search(text or "")
    return f"{match[1].upper()} {match[2]}" if match else ""


def render(n: int, message: Message, tz: tzinfo) -> str:
    """One message as the model sees it. Names are masked later, by the gateway."""
    when = message.sent_at.astimezone(tz).strftime("%a %d %b %Y %H:%M")
    lines = [message.text] if message.text else []
    for attachment in message.attachments:
        if attachment.filename:
            lines.append(f"[{attachment.kind} attached: {attachment.display_name or attachment.filename}]")
        else:
            lines.append("[media left out of the export]")
    body = "\n".join(lines) or "[empty]"
    sender = message.sender or "system"
    return f'<message n="{n}" from="{sender}" at="{when}" group="{message.channel}">\n{body}\n</message>'


async def sort_batch(
    gateway: Gateway,
    messages: list[Message],
    *,
    model: str,
    tz: tzinfo,
    masker: Masker | None = None,
    purpose: str = "sort",
) -> tuple[list[Sorting], Answer]:
    """Label up to BATCH_SIZE consecutive messages in one model call.

    Returns one Sorting per message, in order. A message the model skipped comes back
    with missing=True, so it's dropped and logged, never guessed.
    """
    masker = masker or Masker()
    for message in messages:
        masker.add_name(message.sender)
    blocks = "\n".join(render(n, message, tz) for n, message in enumerate(messages, start=1))
    answer = await gateway.complete(
        purpose=purpose,
        model=model,
        messages=[{"role": "system", "content": PROMPT}, {"role": "user", "content": blocks}],
        schema=SORT_SCHEMA,
        schema_name="sort_batch",
        masker=masker,
    )

    by_number: dict[int, dict] = {}
    for item in answer.data.get("items", []):
        number = item.get("n")
        if isinstance(number, int) and 1 <= number <= len(messages) and number not in by_number:
            by_number[number] = item

    sortings = []
    for number, message in enumerate(messages, start=1):
        item = by_number.get(number)
        if item is None:
            sortings.append(Sorting(message.id, "", "", "", "", "unknown", "neutral", model, missing=True))
            continue
        sortings.append(
            Sorting(
                message_id=message.id,
                kind=item["kind"],
                course=normalize_course(item["course"]),
                quote=item["quote"],
                due_text=item["due_text"],
                basis=item["basis"],
                direction=item["direction"],
                model=model,
            )
        )
    return sortings, answer
