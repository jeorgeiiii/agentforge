"""The Knowledge block asks the API (run-scoped) and returns pages, passages and ready-to-quote citations."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import activities  # noqa: E402
from activities import execute_node  # noqa: E402

pytestmark = pytest.mark.asyncio


async def test_knowledge_block_returns_citations(monkeypatch):
    calls = []

    async def fake_call(method, path, json=None, timeout=None):
        calls.append((method, path, json))
        return {"pages": [{"page_id": 4, "title": "Medicare referrals", "type": "policy", "version": 2,
                           "slug": "medicare-referrals", "text": "Medicare needs a referral letter."}],
                "passages": [{"document_id": 9, "document": "form.pdf", "page": 3, "text": "Form 12B.", "score": 0.8}]}

    monkeypatch.setattr(activities.api_client, "call", fake_call)
    request = {"node": {"id": "kn", "type": "knowledge",
                        "config": {"knowledge_base_id": 7, "query": "{{ $input.question }}", "limit": 5}},
               "input": {"question": "medicare referral"}, "run_input": {"question": "medicare referral"},
               "node_outputs": {}, "labels": {}, "run": {"workflow_id": "wf-1"}}
    out = (await execute_node(request))["outputs"]["main"]
    assert calls[0][0] == "POST" and calls[0][1] == "/internal/knowledge/7/search?workflow_id=wf-1"
    assert calls[0][2] == {"query": "medicare referral", "limit": 5}
    assert out["citations"] == ["[1] Medicare referrals (policy, version 2)", "[2] form.pdf, page 3"]
    assert "[1] Medicare needs a referral letter." in out["text"] and "[2] Form 12B." in out["text"]


async def test_knowledge_base_must_be_a_fixed_number(monkeypatch):
    async def fake_call(*a, **k):
        raise AssertionError("must not reach the API")

    monkeypatch.setattr(activities.api_client, "call", fake_call)
    request = {"node": {"id": "kn", "type": "knowledge", "config": {"knowledge_base_id": "{{ $input.kb }}", "query": "x"}},
               "input": {"kb": 7}, "run_input": {"kb": 7}, "node_outputs": {}, "labels": {}, "run": {"workflow_id": "wf-1"}}
    with pytest.raises(Exception, match="fixed knowledge base"):
        await execute_node(request)


def test_as_an_agent_tool_the_ai_writes_only_the_question():
    from workflow import _default_tool_description, _default_tool_parameters, knowledge_tool_config
    tool = {"name": "policies", "node": {"type": "knowledge", "config": {"knowledge_base_id": 7}}}
    params = _default_tool_parameters(tool)
    assert list(params["properties"]) == ["query"] and params["required"] == ["query"]
    assert "policies" != _default_tool_description(tool) and "cite" in _default_tool_description(tool).lower()
    merged = knowledge_tool_config({"knowledge_base_id": 7}, {"query": "medicare referral", "knowledge_base_id": 99})
    assert merged == {"knowledge_base_id": 7, "query": "medicare referral"}
    fixed = knowledge_tool_config({"knowledge_base_id": 7, "query": "{{ $args.q }}"}, {"query": "ignored"})
    assert fixed["query"] == "{{ $args.q }}"
