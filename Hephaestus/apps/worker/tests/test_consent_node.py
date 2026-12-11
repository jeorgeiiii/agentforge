"""Consent block + Draft messages skipping people who may not be contacted (fake API, fake AI)."""

import json
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import activities  # noqa: E402
from activities import execute_node  # noqa: E402

pytestmark = pytest.mark.asyncio
BLOCKED = {"9876543210"}


@pytest.fixture
def api(monkeypatch):
    state = {"recorded": [], "ai_calls": 0}

    async def fake_api(method, path, json=None, timeout=10):
        if path.startswith("/internal/consent/check"):
            digits = ["".join(ch for ch in str(c) if ch.isdigit())[-10:] for c in json["contacts"]]
            return {"answers": [{"allowed": d not in BLOCKED, "reason": "opted out (replied STOP, 2026-11-01)"}
                                for d in digits]}
        if path.startswith("/internal/consent/record"):
            state["recorded"] += json["entries"]
            return {"saved": [{"status": e["status"]} for e in json["entries"]]}
        return {"type": "api_key", "data": {"api_key": "k"}}

    def handler(request):
        state["ai_calls"] += 1
        count = json.loads(request.content)["messages"][1]["content"].count("<facts ")
        drafts = [{"id": i, "subject": "", "body": "Your appointment is tomorrow."} for i in range(1, count + 1)]
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"drafts": drafts})},
                                                      "finish_reason": "stop"}], "usage": {}})

    async def public_ok(url):
        return None

    monkeypatch.setattr(activities.api_client, "call", fake_api)
    monkeypatch.setattr(activities, "_llm_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(activities, "validate_public_http_url", public_ok)
    return state


def _run(node_type, config, previous):
    return execute_node({"node": {"id": "n", "type": node_type, "config": config}, "input": previous,
                         "run_input": {}, "run": {"workflow_id": "wf-c"}})


PEOPLE = {"rows": [{"name": "Asha", "phone": "+91 98765 43210"}, {"name": "Ravi", "phone": "9123456780"}]}


async def test_check_splits_the_list_with_reasons(api):
    out = (await _run("consent", {"action": "check", "contact_field": "phone", "channel": "sms"}, PEOPLE))["outputs"]["main"]
    assert [r["name"] for r in out["rows"]] == ["Ravi"] and out["blocked"][0]["blocked_reason"].startswith("opted out")


async def test_stop_replies_are_recorded_complaints_are_not(api):
    replies = {"rows": [{"from": "9123456780", "body": "STOP"},
                        {"from": "9000000001", "body": "Stop sending me late invoices, fix your billing"}]}
    out = (await _run("consent", {"action": "record_replies", "contact_field": "from", "message_field": "body",
                                  "channel": "whatsapp"}, replies))["outputs"]["main"]
    assert out["opted_out"] == 1 and [e["contact"] for e in api["recorded"]] == ["9123456780"]


async def test_drafts_skip_people_who_may_not_be_contacted(api):
    out = (await _run("draft_message", {"brief": "Remind about tomorrow", "channel": "sms", "model": "m",
                                        "credential_id": 1, "contact_field": "phone"}, PEOPLE))["outputs"]["main"]
    assert [r["name"] for r in out["rows"]] == ["Ravi"] and [r["name"] for r in out["skipped"]] == ["Asha"]
    assert "1 skipped" in out["text"]
    calls = api["ai_calls"]
    none = (await _run("draft_message", {"brief": "x", "channel": "sms", "model": "m", "credential_id": 1,
                                         "contact_field": "phone"}, {"rows": [PEOPLE["rows"][0]]}))["outputs"]["main"]
    assert none["rows"] == [] and api["ai_calls"] == calls  # no AI call when nobody may be contacted
