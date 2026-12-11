"""Native Claude (gap 8a): the translation between the worker's chat format and Claude's, and the SDK call."""
import asyncio
import json
import sys
import types

import pytest

import claude_adapter as ca


def test_system_tools_and_tool_results_are_translated():
    body = {"model": "claude-opus-5-5", "temperature": 0.3, "max_tokens": 99999, "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": "You are the clinic assistant."},
                {"role": "user", "content": "Critical labs?"},
                {"role": "assistant", "content": "", "tool_calls": [
                    {"id": "t1", "type": "function", "function": {"name": "clinic_records", "arguments": '{"action": "find"}'}},
                    {"id": "t2", "type": "function", "function": {"name": "clinic_records", "arguments": "{}"}}]},
                {"role": "tool", "tool_call_id": "t1", "content": '{"rows": []}'},
                {"role": "tool", "tool_call_id": "t2", "content": '{"rows": [1]}'},
                {"role": "system", "content": "Cite your sources."}],
            "tools": [{"type": "function", "function": {"name": "clinic_records", "description": "Look up objects",
                                                        "parameters": {"type": "object", "properties": {"action": {"type": "string"}}}}}]}
    params = ca.to_claude(body)
    assert "temperature" not in params and params["max_tokens"] == ca.MAX_TOKENS_CAP
    assert params["system"].startswith("You are the clinic assistant.") and "Cite your sources." in params["system"]
    assert ca.JSON_ONLY in params["system"]
    roles = [m["role"] for m in params["messages"]]
    assert roles == ["user", "assistant", "user"]                       # both tool results in ONE user turn
    assert [b["tool_use_id"] for b in params["messages"][2]["content"]] == ["t1", "t2"]
    assert params["messages"][1]["content"][0] == {"type": "tool_use", "id": "t1", "name": "clinic_records", "input": {"action": "find"}}
    assert params["tools"] == [{"name": "clinic_records", "description": "Look up objects",
                                "input_schema": {"type": "object", "properties": {"action": {"type": "string"}}}}]
    assert params["fallbacks"] == "default" and params["betas"] == [ca.FALLBACK_BETA]   # refusal fallback on
    assert "fallbacks" not in ca.to_claude({**body, "model": "claude-haiku-5-5"})        # Haiku: no server fallback


def test_claude_blocks_are_sent_back_unchanged():
    thinking = {"type": "thinking", "thinking": "", "signature": "sig"}
    use = {"type": "tool_use", "id": "t9", "name": "x", "input": {}}
    choice, usage = ca.from_claude({"content": [thinking, {"type": "text", "text": "Checking."}, use],
                                    "stop_reason": "tool_use", "model": "claude-opus-5-5",
                                    "usage": {"input_tokens": 100, "cache_read_input_tokens": 50, "output_tokens": 20}},
                                   "claude-opus-5-5")
    assert choice["finish_reason"] == "tool_calls" and choice["message"]["content"] == "Checking."
    assert json.loads(choice["message"]["tool_calls"][0]["function"]["arguments"]) == {}
    assert usage == {"input_tokens": 150, "output_tokens": 20, "llm_calls": 1}
    params = ca.to_claude({"messages": [{"role": "user", "content": "hi"}, choice["message"],
                                        {"role": "tool", "tool_call_id": "t9", "content": "ok"}]})
    assert params["messages"][1]["content"] == [thinking, {"type": "text", "text": "Checking."}, use]   # unchanged


def test_a_refusal_becomes_a_clear_message():
    choice, _ = ca.from_claude({"content": [], "stop_reason": "refusal", "stop_details": {"category": "cyber"}}, "m")
    assert choice["finish_reason"] == "refusal" and "declined" in choice["message"]["content"] and "cyber" in choice["message"]["content"]


def test_claude_keys_are_recognised():
    assert ca.is_claude_key({"provider": "anthropic"}) and ca.is_claude_key({"base_url": "https://api.anthropic.com/v1"})
    assert not ca.is_claude_key({"base_url": "https://api.groq.com/openai/v1"})


def test_the_sdk_call_and_error_mapping(monkeypatch):
    import anthropic

    seen = {}

    class FakeMessage:
        def model_dump(self, mode="json"):
            return {"content": [{"type": "text", "text": "Hello"}], "stop_reason": "end_turn", "model": "claude-opus-5-5",
                    "usage": {"input_tokens": 3, "output_tokens": 1}}

    class FakeMessages:
        async def create(self, **params):
            seen.update(params)
            if params["messages"][0]["content"] == "rate":
                raise anthropic.RateLimitError("slow down", response=_resp(429), body=None)
            return FakeMessage()

    class FakeClient:
        def __init__(self, **kwargs):
            seen["client"] = kwargs
            self.beta = types.SimpleNamespace(messages=FakeMessages())

        async def close(self):
            seen["closed"] = True

    monkeypatch.setattr(anthropic, "AsyncAnthropic", FakeClient)
    choice, usage = asyncio.run(ca.chat("sk-ant-x", "https://api.anthropic.com/v1", {"messages": [{"role": "user", "content": "hi"}]}))
    assert choice["message"]["content"] == "Hello" and usage["output_tokens"] == 1
    assert seen["client"]["base_url"] == "https://api.anthropic.com" and seen["model"] == "claude-opus-5-5" and seen["closed"]
    with pytest.raises(ca.RetryableClaudeError):
        asyncio.run(ca.chat("k", None, {"messages": [{"role": "user", "content": "rate"}]}))


def _resp(status):
    import httpx2

    return httpx2.Response(status, request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages"))
