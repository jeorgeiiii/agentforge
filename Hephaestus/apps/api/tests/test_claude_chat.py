"""Native Claude for the assistant and AI proposals (gap 8a): replies come back in the OpenAI shape the editor reads."""
import asyncio
import json
import types

import anthropic
import httpx
import pytest

from app.services import claude_chat

FINAL = {"content": [{"type": "text", "text": "Hello there"}], "stop_reason": "end_turn", "model": "claude-opus-5-5",
         "usage": {"input_tokens": 12, "output_tokens": 3}}


class _Msg:
    def __init__(self, data):
        self.data = data

    def model_dump(self, mode="json"):
        return self.data


def fake_client(monkeypatch, final=FINAL, pieces=("Hello", " there"), fail_status=None):
    seen = {}

    def maybe_fail():
        if fail_status:
            response = httpx.Response(fail_status, request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"))
            raise anthropic.APIStatusError("busy", response=response, body=None)

    class Stream:
        def __init__(self):
            async def gen():
                for p in pieces:
                    yield p
            self.text_stream = gen()

        async def get_final_message(self):
            return _Msg(final)

    class Manager:
        async def __aenter__(self):
            maybe_fail()
            return Stream()

        async def __aexit__(self, *a):
            seen["stream_closed"] = True

    class Messages:
        async def create(self, **params):
            seen["params"] = params
            maybe_fail()
            return _Msg(final)

        def stream(self, **params):
            seen["params"] = params
            return Manager()

    class Client:
        def __init__(self, **kwargs):
            seen["client"] = kwargs
            self.beta = types.SimpleNamespace(messages=Messages())

        async def close(self):
            seen["closed"] = True

    monkeypatch.setattr(anthropic, "AsyncAnthropic", Client)
    return seen


BODY = {"model": "claude-opus-5-5", "temperature": 0.2, "messages": [{"role": "system", "content": "Be brief."},
                                                                     {"role": "user", "content": "Hi"}]}


def test_complete_answers_in_openai_shape(monkeypatch):
    seen = fake_client(monkeypatch)
    status, data = asyncio.run(claude_chat.complete("sk-ant", BODY, "https://api.anthropic.com/v1"))
    assert status == 200 and data["choices"][0]["message"] == {"role": "assistant", "content": "Hello there"}
    assert data["usage"] == {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15}
    assert seen["params"]["system"] == "Be brief." and "temperature" not in seen["params"]
    assert seen["client"]["base_url"] == "https://api.anthropic.com" and seen["closed"]


def test_stream_sends_openai_chunks_then_usage_and_done(monkeypatch):
    seen = fake_client(monkeypatch)

    async def go():
        stream = claude_chat.ClaudeStream("sk-ant", {**BODY, "stream": True})
        assert await stream.open() is None
        return [line async for line in stream.lines()], stream.usage
    lines, usage = asyncio.run(go())
    assert lines[-1] == "data: [DONE]"
    deltas = [json.loads(l[5:])["choices"][0]["delta"].get("content") for l in lines[:-1]]
    assert deltas[:2] == ["Hello", " there"] and deltas[2] is None
    assert json.loads(lines[-2][5:])["usage"]["completion_tokens"] == 3 and usage["prompt_tokens"] == 12
    assert seen["stream_closed"] and seen["closed"]


def test_a_refusal_is_said_not_left_empty(monkeypatch):
    fake_client(monkeypatch, final={"content": [], "stop_reason": "refusal", "usage": {}}, pieces=())

    async def go():
        stream = claude_chat.ClaudeStream("k", BODY)
        await stream.open()
        return [line async for line in stream.lines()]
    first = json.loads(asyncio.run(go())[0][5:])
    assert "declined" in first["choices"][0]["delta"]["content"]


def test_rate_limit_keeps_its_status(monkeypatch):
    fake_client(monkeypatch, fail_status=429)
    status, data = asyncio.run(claude_chat.complete("k", BODY))
    assert status == 429 and "error" in data

    async def go():
        return await claude_chat.ClaudeStream("k", BODY).open()
    assert asyncio.run(go())[0] == 429


def test_assistant_uses_claude_when_its_key_is_set(monkeypatch):
    from app import hephaestus
    from app.config import get_settings

    settings = get_settings()
    for name, value in (("hephaestus_api_url", ""), ("hephaestus_api_key", ""), ("copilot_api_url", ""),
                        ("copilot_api_key", ""), ("anthropic_api_key", "sk-ant"), ("anthropic_model", "claude-sonnet-5-5"),
                        ("groq_api_key", "gsk")):
        monkeypatch.setattr(settings, name, value)
    url, model, headers = hephaestus._provider()
    assert (url, model, headers) == ("anthropic", "claude-sonnet-5-5", {"x-api-key": "sk-ant"})
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    assert hephaestus._provider()[0].startswith("https://api.groq.com")      # Groq unchanged when no Claude key
