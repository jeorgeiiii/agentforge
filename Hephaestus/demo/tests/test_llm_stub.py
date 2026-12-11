"""Deterministic stand-in model: OpenAI chat-completions shape, rules chosen by agent marker and last message."""

import json

from fastapi.testclient import TestClient

from demo.llm_stub.app import create_app, reply

RULES = [
    {"agent": "receptionist", "last_role": "user", "last_contains": "chest", "tool": "create_urgent_task",
     "args": {"patient_id": "P001", "priority": "urgent"}},
    {"agent": "receptionist", "last_role": "tool", "content": "I've let Dr. Rao know right away."},
    {"system_contains": "Classify", "json": {"results": [{"category": "clinical", "confidence": "high"}]}},
]


def body(system, *messages):
    return {"model": "stub", "messages": [{"role": "system", "content": system}, *messages]}


def test_tool_call_reply_in_openai_shape():
    out = reply(body("[agent:receptionist] You are the front desk.", {"role": "user", "content": "chest pain"}), RULES)
    message = out["choices"][0]["message"]
    assert message["role"] == "assistant" and message["content"] is None
    [call] = message["tool_calls"]
    assert call["type"] == "function" and call["function"]["name"] == "create_urgent_task"
    assert json.loads(call["function"]["arguments"]) == {"patient_id": "P001", "priority": "urgent"}
    assert out["choices"][0]["finish_reason"] == "tool_calls" and out["usage"]["prompt_tokens"] > 0


def test_text_and_json_replies():
    after_tool = body("[agent:receptionist] x", {"role": "user", "content": "chest"},
                      {"role": "tool", "tool_call_id": "c1", "content": "{}"})
    assert reply(after_tool, RULES)["choices"][0]["message"]["content"] == "I've let Dr. Rao know right away."
    classified = reply(body("Classify each item", {"role": "user", "content": "x"}), RULES)
    assert json.loads(classified["choices"][0]["message"]["content"])["results"][0]["category"] == "clinical"


def test_unmatched_is_neutral_and_deterministic():
    one = reply(body("[agent:other] y", {"role": "user", "content": "hello"}), RULES)
    assert one == reply(body("[agent:other] y", {"role": "user", "content": "hello"}), RULES)
    assert one["choices"][0]["message"]["content"].startswith("(stub)")


def test_http_wrapper(tmp_path):
    path = tmp_path / "script.json"
    path.write_text(json.dumps(RULES))
    client = TestClient(create_app(path))
    out = client.post("/v1/chat/completions", json=body("[agent:receptionist] z", {"role": "user", "content": "chest"}))
    assert out.status_code == 200 and out.json()["choices"][0]["message"]["tool_calls"]
