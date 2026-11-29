"""Telegram: live group messages in, through the Bot API with long polling. See docs/04-ingestion.md#telegram-s7.

No bot framework: plain httpx, so the kill switch can cancel a poll mid-request.
Sending lives in tools/notify.py, which only ever messages the student.
"""

from __future__ import annotations

import mimetypes
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from homing.records import Attachment, AttachmentKind, Message
from homing.sources.whatsapp import kind_for_filename

SOURCE = "telegram"
BOT_API_FILE_LIMIT = 20 * 1024 * 1024  # the Bot API can't download bigger files


class TelegramClient:
    def __init__(self, token: str, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._token = token
        self._api = httpx.AsyncClient(
            base_url=f"https://api.telegram.org/bot{token}", timeout=70, transport=transport
        )
        self._files = httpx.AsyncClient(
            base_url=f"https://api.telegram.org/file/bot{token}", timeout=120, transport=transport
        )

    async def aclose(self) -> None:
        await self._api.aclose()
        await self._files.aclose()

    async def _call(self, method: str, **params: Any) -> Any:
        # Errors never carry the request URL: it contains the bot token.
        try:
            response = await self._api.post(f"/{method}", json=params)
        except httpx.HTTPError as error:
            raise TelegramError(f"{method}: {type(error).__name__}") from None
        return self._result(method, response)

    async def send_document(self, chat_id: int | str, path: Path, *, caption: str = "") -> dict[str, Any]:
        """Send a file Homing wrote (a study kit) to one chat."""
        try:
            response = await self._api.post(
                "/sendDocument",
                data={"chat_id": str(chat_id), "caption": caption[:1024]},
                files={"document": (path.name, path.read_bytes(),
                                    mimetypes.guess_type(path.name)[0] or "application/octet-stream")},
            )
        except httpx.HTTPError as error:
            raise TelegramError(f"sendDocument: {type(error).__name__}") from None
        return self._result("sendDocument", response)

    @staticmethod
    def _result(method: str, response: httpx.Response) -> Any:
        try:
            payload = response.json()
        except ValueError:
            raise TelegramError(f"{method}: HTTP {response.status_code}, not JSON") from None
        if not payload.get("ok"):
            raise TelegramError(f"{method}: {payload.get('description', response.status_code)}")
        return payload["result"]

    async def get_me(self) -> dict[str, Any]:
        return await self._call("getMe")

    async def get_updates(self, offset: int | None, timeout: int = 50) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"timeout": timeout, "allowed_updates": ["message"]}
        if offset is not None:
            params["offset"] = offset
        return await self._call("getUpdates", **params)

    async def send_message(self, chat_id: int | str, text: str, *, html: bool = True) -> dict[str, Any]:
        params: dict[str, Any] = {"chat_id": chat_id, "text": text[:4096], "disable_web_page_preview": True}
        if html:
            params["parse_mode"] = "HTML"
        return await self._call("sendMessage", **params)

    async def download(self, file_id: str, destination: Path) -> Path:
        info = await self._call("getFile", file_id=file_id)
        size = info.get("file_size") or 0
        if size > BOT_API_FILE_LIMIT:
            raise TelegramError(f"file is {size // (1024 * 1024)} MB, over the Bot API's 20 MB limit")
        try:
            response = await self._files.get(f"/{info['file_path']}")
        except httpx.HTTPError as error:
            raise TelegramError(f"download: {type(error).__name__}") from None
        if response.status_code != 200:
            raise TelegramError(f"download: HTTP {response.status_code}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(response.content[: BOT_API_FILE_LIMIT + 1])
        return destination


class TelegramError(Exception):
    pass


def sender_name(user: dict[str, Any]) -> str:
    name = " ".join(part for part in (user.get("first_name"), user.get("last_name")) if part)
    return name or user.get("username") or str(user.get("id"))


def to_message(update: dict[str, Any]) -> Message | None:
    """A group message as a Message record. Private chats and service messages return None."""
    message = update.get("message")
    if not message:
        return None
    chat = message.get("chat", {})
    if chat.get("type") not in ("group", "supergroup"):
        return None
    attachments: list[Attachment] = []
    document = message.get("document")
    if document:
        name = document.get("file_name") or f"document-{document.get('file_unique_id', '')}"
        attachments.append(
            Attachment(name, kind_for_filename(name), False, f"telegram:{document['file_id']}", name)
        )
    photos = message.get("photo")
    if photos:
        best = photos[-1]
        name = f"photo-{best.get('file_unique_id', '')}.jpg"
        attachments.append(Attachment(name, AttachmentKind.IMAGE, False, f"telegram:{best['file_id']}", name))
    text = message.get("text") or message.get("caption") or ""
    if not text and not attachments:
        return None
    replied = message.get("reply_to_message") or {}
    return Message(
        id=f"tg:{chat['id']}:{message['message_id']}",
        source=SOURCE,
        channel=chat.get("title") or str(chat["id"]),
        sender=sender_name(message.get("from", {})),
        sent_at=datetime.fromtimestamp(message["date"], UTC),
        text=text,
        attachments=tuple(attachments),
        reply_to=f"tg:{chat['id']}:{replied['message_id']}" if replied.get("message_id") else None,
    )


def student_command(update: dict[str, Any], student_id: str) -> str | None:
    """'/stop', '/status' or '/brief' sent privately by the student; None for anything else.

    Commands from anyone else are ignored, and nobody else ever gets a reply.
    """
    message = update.get("message") or {}
    if message.get("chat", {}).get("type") != "private":
        return None
    if str(message.get("from", {}).get("id")) != str(student_id):
        return None
    text = (message.get("text") or "").strip().lower()
    command = text.split()[0].split("@")[0] if text.startswith("/") else ""
    return command if command in ("/stop", "/status", "/brief", "/start") else None


def student_question(update: dict[str, Any], student_id: str) -> str | None:
    """A question the student sent the bot privately ("where is CSC 505 tomorrow?"); None for anything else.
    Nobody else can ask, and Homing never answers in a group."""
    message = update.get("message") or {}
    if message.get("chat", {}).get("type") != "private" or str(message.get("from", {}).get("id")) != str(student_id):
        return None
    text = (message.get("text") or "").strip()
    return text if text and not text.startswith("/") else None
