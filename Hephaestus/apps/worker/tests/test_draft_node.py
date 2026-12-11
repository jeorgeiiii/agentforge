"""#8 Draft messages inside workflows, against a fake AI (no real calls, no tokens)."""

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

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls.append(body)
        count = body["messages"][1]["content"].count("<facts ")
        drafts = [{"id": i, "subject": "Payment reminder",
                   "body": "Dear Royal Ceramics, ₹24,245.46 for INV-7010 is overdue." if i == 1
                   else "Dear customer, please pay ₹99,999 now."} for i in range(1, count + 1)]   # 2nd invents an amount
        return httpx.Response(200, json={"model": body["model"], "choices": [
            {"message": {"role": "assistant", "content": json.dumps({"drafts": drafts})}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 80, "completion_tokens": 40}})

    async def fake_api(method, path, json=None, timeout=10):
        return {"type": "api_key", "data": {"api_key": "sk-test"}}

    async def public_ok(url):
        return None

    monkeypatch.setattr(activities, "_llm_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(activities.api_client, "call", fake_api)
    monkeypatch.setattr(activities, "validate_public_http_url", public_ok)
    return calls


def _request(config, previous=None):
    return {"node": {"id": "d", "type": "draft_message", "config": {"model": "m", "credential_id": 1, "channel": "email",
                                                                    "brief": "Ask for payment", **config}},
            "input": previous, "run_input": {}, "run": {"workflow_id": "wf-d"}}


async def test_one_draft_never_sends_and_is_checked(fake_ai):
    facts = {"customer": "Royal Ceramics", "invoice": "INV-7010", "amount_inr": 24245.46}
    out = (await execute_node(_request({"facts": facts})))["outputs"]["main"]
    assert out["status"] == "draft - needs approval" and out["warnings"] == [] and out["needs_attention"] is False
    assert out["text"].startswith("Subject: Payment reminder")
    assert "English" in fake_ai[0]["messages"][0]["content"]


async def test_a_list_gets_one_draft_each_and_bad_ones_are_flagged(fake_ai):
    rows = {"rows": [{"customer": "Royal Ceramics", "invoice": "INV-7010", "amount_inr": 24245.46},
                     {"customer": "Coastal Spices", "invoice": "INV-7044", "amount_inr": 7075.28}]}
    out = (await execute_node(_request({"tone": "firm"}, rows)))["outputs"]["main"]
    assert out["rows"][0]["warnings"] == "" and "99999" in out["rows"][1]["warnings"]
    assert out["needs_attention"] == 1 and "1 need attention" in out["text"] and len(fake_ai) == 1
