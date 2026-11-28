"""The model gateway, against a fake model server. No network, no key."""

import asyncio
import json

import httpx
import pytest

from homing.llm.gateway import BudgetExceeded, CacheMiss, Gateway, ModelError
from homing.privacy import Masker
from homing.store.repo import Store

SCHEMA = {
    "type": "object",
    "properties": {"kind": {"type": "string", "enum": ["deadline", "noise"]}, "quote": {"type": "string"}},
    "required": ["kind", "quote"],
    "additionalProperties": False,
}


def reply(content: str, status: int = 200, tokens: int = 10) -> httpx.Response:
    return httpx.Response(
        status,
        json={
            "choices": [{"message": {"content": content}}],
            "usage": {
                "prompt_tokens": tokens,
                "completion_tokens": tokens,
                "completion_tokens_details": {"reasoning_tokens": tokens // 2},
            },
        },
    )


class FakeModel:
    """Plays back a list of responses and keeps every request body."""

    def __init__(self, responses: list[httpx.Response]) -> None:
        self.responses = list(responses)
        self.requests: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(json.loads(request.content))
        return self.responses.pop(0)


async def no_sleep(_seconds: float) -> None:
    return None


def make_gateway(tmp_path, fake: FakeModel, *, budget: int = 1_000_000, mock: bool = False) -> Gateway:
    return Gateway(
        base_url="https://model.test/v1",
        api_key="test-key",
        store=Store.open(tmp_path / "homing.db"),
        trace=None,
        run_id="r_test",
        token_budget=budget,
        mock=mock,
        transport=httpx.MockTransport(fake),
        sleep=no_sleep,
    )


def ask(gateway: Gateway, text: str = "Ada Rep: CSC 505 due Thursday", masker: Masker | None = None):
    return asyncio.run(
        gateway.complete(
            purpose="sort",
            model="m",
            messages=[{"role": "user", "content": text}],
            schema=SCHEMA,
            schema_name="sort",
            masker=masker,
        )
    )


def test_answer_then_cache_hit(tmp_path):
    fake = FakeModel([reply('{"kind": "deadline", "quote": "due Thursday"}')])
    gateway = make_gateway(tmp_path, fake)
    first = ask(gateway)
    second = ask(gateway)
    assert first.data == {"kind": "deadline", "quote": "due Thursday"}
    assert not first.cache_hit and second.cache_hit
    assert len(fake.requests) == 1
    body = fake.requests[0]
    assert body["response_format"]["type"] == "json_schema"
    assert body["max_tokens"] == 8000


def test_retries_server_errors_and_empty_answers(tmp_path):
    fake = FakeModel([reply("", status=503), reply(""), reply('{"kind": "noise", "quote": "ok"}')])
    answer = ask(make_gateway(tmp_path, fake))
    assert answer.data["kind"] == "noise"
    assert answer.attempts == 3


def test_asks_again_once_when_the_json_is_wrong(tmp_path):
    fake = FakeModel([reply('{"kind": "party"}'), reply('{"kind": "noise", "quote": "x"}')])
    answer = ask(make_gateway(tmp_path, fake))
    assert answer.data["kind"] == "noise"
    assert "didn't match" in fake.requests[1]["messages"][-1]["content"]


def test_gives_up_on_a_second_wrong_answer(tmp_path):
    fake = FakeModel([reply('{"kind": "party"}'), reply("not json")])
    with pytest.raises(ModelError):
        ask(make_gateway(tmp_path, fake))


def test_client_errors_are_not_retried(tmp_path):
    fake = FakeModel([reply("", status=401)])
    with pytest.raises(ModelError):
        ask(make_gateway(tmp_path, fake))
    assert len(fake.requests) == 1


def test_budget_stops_new_calls(tmp_path):
    fake = FakeModel([reply('{"kind": "noise", "quote": "a"}', tokens=600)])
    gateway = make_gateway(tmp_path, fake, budget=1000)
    ask(gateway, "first message")
    with pytest.raises(BudgetExceeded):
        ask(gateway, "second message")


def test_mock_mode_uses_only_the_cache(tmp_path):
    with pytest.raises(CacheMiss):
        ask(make_gateway(tmp_path, FakeModel([]), mock=True))


def test_names_and_numbers_never_reach_the_model(tmp_path):
    fake = FakeModel([reply('{"kind": "deadline", "quote": "Person 01: call [number 1]"}')])
    masker = Masker()
    masker.add_name("Ada Rep")
    answer = ask(make_gateway(tmp_path, fake), "Ada Rep: call 08012345678", masker)
    sent = fake.requests[0]["messages"][0]["content"]
    assert sent == "Person 01: call [number 1]"
    assert answer.data["quote"] == "Ada Rep: call 08012345678"
