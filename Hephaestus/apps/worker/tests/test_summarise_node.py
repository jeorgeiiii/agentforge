"""Summarise with sources inside a workflow, with a fake AI."""

import json
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import activities  # noqa: E402
from activities import execute_node  # noqa: E402

pytestmark = pytest.mark.asyncio


@pytest.fixture
def fake_ai(monkeypatch):
    calls = []

    def handler(request):
        body = json.loads(request.content)
        calls.append(body)
        answer = {"statements": [{"text": "Ticket T-9 is open since 2026-11-01.", "kind": "fact", "sources": ["T-9"]},
                                 {"text": "Refund of 4500 promised.", "kind": "fact", "sources": ["T-9"]}],
                  "gaps": [], "conflicts": []}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(answer)}, "finish_reason": "stop"}],
                                         "usage": {"prompt_tokens": 90, "completion_tokens": 30}})

    async def fake_api(method, path, json=None, timeout=10):
        return {"type": "api_key", "data": {"api_key": "k"}}

    async def public_ok(url):
        return None

    monkeypatch.setattr(activities, "_llm_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(activities.api_client, "call", fake_api)
    monkeypatch.setattr(activities, "validate_public_http_url", public_ok)
    return calls


async def test_summary_of_the_previous_blocks_rows_with_checked_citations(fake_ai):
    previous = {"rows": [{"ticket": "T-9", "status": "open", "opened": "2026-11-01", "last_note": "customer upset"}]}
    out = (await execute_node({"node": {"id": "s", "type": "summarise", "config": {
        "focus": "What a manager must know", "id_field": "ticket", "model": "m", "credential_id": 1}},
        "input": previous, "run_input": {}, "run": {"workflow_id": "wf-s"}}))["outputs"]["main"]
    assert [s["verified"] for s in out["statements"]] == [True, False]  # 4500 is in no record
    assert out["needs_attention"] and "1 statement(s) could not be verified" in out["warnings"][0]
    assert "[T-9]" in out["text"] and '<record id="T-9">' in fake_ai[0]["messages"][1]["content"]


async def test_nothing_to_summarise_costs_nothing(fake_ai):
    out = (await execute_node({"node": {"id": "s", "type": "summarise", "config": {
        "focus": "x", "model": "m", "credential_id": 1}}, "input": {"rows": []}, "run_input": {},
        "run": {"workflow_id": "wf-s"}}))["outputs"]["main"]
    assert out["text"].startswith("Nothing to summarise") and fake_ai == []
