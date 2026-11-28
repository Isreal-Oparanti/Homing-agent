"""The one door to the model. See docs/06-models.md#the-gateway-llmgatewaypy.

Every call goes through complete(), which:
1. masks names and numbers (when given a Masker) before anything is sent;
2. answers from the cache if this exact request was made before (mock mode uses only the cache);
3. refuses once the run's token budget is used up;
4. retries 408/409/429/5xx, timeouts, connection errors and empty answers, with backoff;
5. checks the JSON against the schema, and asks once more if it doesn't match;
6. records tokens, time and attempts in model_calls and in the trace.
"""

from __future__ import annotations

import asyncio
import copy
import hashlib
import json
import random
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx

from homing.audit.trace import Trace
from homing.llm.schemas import validate
from homing.privacy import Masker
from homing.store.repo import Store

RETRYABLE_STATUS = {408, 409, 429, 500, 502, 503, 504}


class ModelError(Exception):
    """The model couldn't give a usable answer."""


class BudgetExceeded(ModelError):
    """This run has used its token budget. The run stops cleanly."""


class CacheMiss(ModelError):
    """Mock mode has no recorded answer for this request."""


@dataclass(frozen=True)
class Answer:
    data: Any
    cache_hit: bool
    prompt_tokens: int
    completion_tokens: int
    reasoning_tokens: int
    ms: int
    attempts: int


@dataclass
class _Usage:
    prompt: int = 0
    completion: int = 0
    reasoning: int = 0

    def add(self, usage: dict[str, Any]) -> None:
        self.prompt += int(usage.get("prompt_tokens") or 0)
        self.completion += int(usage.get("completion_tokens") or 0)
        details = usage.get("completion_tokens_details") or {}
        self.reasoning += int(details.get("reasoning_tokens") or 0)


def cache_key(model: str, messages: list[dict[str, Any]], schema: dict[str, Any]) -> str:
    blob = json.dumps(
        {"model": model, "messages": messages, "schema": schema},
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _mask_messages(messages: list[dict[str, Any]], masker: Masker) -> list[dict[str, Any]]:
    masked = copy.deepcopy(messages)
    for message in masked:
        content = message.get("content")
        if isinstance(content, str):
            message["content"] = masker.mask(content)
        elif isinstance(content, list):
            for part in content:
                if part.get("type") == "text":
                    part["text"] = masker.mask(part["text"])
    return masked


class Gateway:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        store: Store,
        trace: Trace | None,
        run_id: str | None,
        token_budget: int,
        mock: bool = False,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        max_attempts: int = 4,
        timeout_s: float = 90.0,
    ) -> None:
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = httpx.AsyncClient(
            base_url=base_url, headers=headers, timeout=timeout_s, transport=transport
        )
        self._store = store
        self._trace = trace
        self._run_id = run_id
        self._budget = token_budget
        self._mock = mock
        self._sleep = sleep
        self._max_attempts = max_attempts

    async def aclose(self) -> None:
        await self._client.aclose()

    async def complete(
        self,
        *,
        purpose: str,
        model: str,
        messages: list[dict[str, Any]],
        schema: dict[str, Any],
        schema_name: str,
        masker: Masker | None = None,
        max_tokens: int = 8000,
        reasoning_effort: str | None = "low",
    ) -> Answer:
        sent = _mask_messages(messages, masker) if masker else messages
        key = cache_key(model, sent, schema)

        cached = self._store.cache_get(key)
        if cached is not None:
            self._account(purpose, model, key, _Usage(), ms=0, attempts=0, cache_hit=True)
            data = masker.unmask(cached) if masker else cached
            return Answer(data, True, 0, 0, 0, 0, 0)
        if self._mock:
            raise CacheMiss(f"Mock mode has no recorded answer for this {purpose} request.")

        used = self._store.tokens_used(self._run_id)
        if used >= self._budget:
            raise BudgetExceeded(f"Token budget used: {used:,} of {self._budget:,}.")

        body: dict[str, Any] = {
            "model": model,
            "messages": sent,
            "max_tokens": max_tokens,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": schema_name, "schema": schema},
            },
        }
        if reasoning_effort:
            body["reasoning_effort"] = reasoning_effort

        usage = _Usage()
        started = time.perf_counter()
        try:
            data, attempts = await self._post_with_retries(body, schema, usage)
        except ModelError as error:
            ms = int((time.perf_counter() - started) * 1000)
            attempts = getattr(error, "attempts", self._max_attempts)
            self._account(purpose, model, key, usage, ms=ms, attempts=attempts, cache_hit=False, failed=True)
            raise
        ms = int((time.perf_counter() - started) * 1000)
        self._store.cache_put(key, data, datetime.now(UTC))
        self._account(purpose, model, key, usage, ms=ms, attempts=attempts, cache_hit=False)
        return Answer(
            masker.unmask(data) if masker else data,
            False,
            usage.prompt,
            usage.completion,
            usage.reasoning,
            ms,
            attempts,
        )

    async def _post_with_retries(
        self, body: dict[str, Any], schema: dict[str, Any], usage: _Usage
    ) -> tuple[Any, int]:
        messages = list(body["messages"])
        asked_again = False
        last_problem = ""
        for attempt in range(1, self._max_attempts + 1):
            try:
                response = await self._client.post(
                    "/chat/completions", json={**body, "messages": messages}
                )
            except (httpx.TimeoutException, httpx.TransportError) as error:
                last_problem = f"{type(error).__name__}"
                await self._backoff(attempt)
                continue

            if response.status_code in RETRYABLE_STATUS:
                last_problem = f"HTTP {response.status_code}"
                await self._backoff(attempt)
                continue
            if response.status_code != 200:
                error = ModelError(f"HTTP {response.status_code}: {response.text[:200]}")
                error.attempts = attempt  # type: ignore[attr-defined]
                raise error

            payload = response.json()
            usage.add(payload.get("usage") or {})
            content = ((payload.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            content = content.strip()
            if not content:
                last_problem = "empty answer (it may have spent max_tokens on reasoning)"
                await self._backoff(attempt)
                continue

            try:
                data = json.loads(content)
                problems = validate(data, schema)
            except json.JSONDecodeError as error:
                problems = [f"not valid JSON ({error.msg})"]
            if not problems:
                return data, attempt
            if asked_again:
                error = ModelError(f"Answer didn't match the schema: {'; '.join(problems[:3])}")
                error.attempts = attempt  # type: ignore[attr-defined]
                raise error
            asked_again = True
            last_problem = problems[0]
            messages = messages + [
                {"role": "assistant", "content": content},
                {
                    "role": "user",
                    "content": "That answer didn't match the required JSON schema: "
                    + "; ".join(problems[:5])
                    + ". Answer again with JSON only.",
                },
            ]
        raise ModelError(f"Gave up after {self._max_attempts} attempts: {last_problem}")

    async def _backoff(self, attempt: int) -> None:
        if attempt < self._max_attempts:
            await self._sleep(min(2 ** (attempt - 1), 16) + random.uniform(0, 0.5))

    def _account(
        self,
        purpose: str,
        model: str,
        key: str,
        usage: _Usage,
        *,
        ms: int,
        attempts: int,
        cache_hit: bool,
        failed: bool = False,
    ) -> None:
        self._store.record_model_call(
            run_id=self._run_id,
            at=datetime.now(UTC),
            purpose=purpose,
            model=model,
            prompt_tokens=usage.prompt,
            completion_tokens=usage.completion,
            reasoning_tokens=usage.reasoning,
            ms=ms,
            attempts=attempts,
            cache_hit=cache_hit,
            cache_key=key,
        )
        if self._trace is not None:
            outcome = "failed" if failed else "from cache" if cache_hit else "answered"
            self._trace.emit(
                "model_call",
                f"{purpose} on {model}: {outcome}, {usage.prompt + usage.completion:,} tokens, {ms} ms",
                purpose=purpose,
                model=model,
                prompt_tokens=usage.prompt,
                completion_tokens=usage.completion,
                reasoning_tokens=usage.reasoning,
                ms=ms,
                attempts=attempts,
                cache_hit=cache_hit,
                failed=failed,
            )
