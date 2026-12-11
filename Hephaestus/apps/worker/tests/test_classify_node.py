"""#5 Classify & route inside workflows, against a fake AI (no real calls, no tokens)."""

import json
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import activities  # noqa: E402
from activities import execute_node  # noqa: E402

pytestmark = pytest.mark.asyncio
CATEGORIES = [{"name": "billing", "route_to": "Accounts"}, {"name": "delay", "route_to": "Operations"}]


@pytest.fixture
def fake_ai(monkeypatch):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls.append(body)
        items = body["messages"][1]["content"].count("<item ")
        results = [{"id": i, "category": "delay" if "late" in body["messages"][1]["content"].split("<item ")[i] else "billing",
                    "confidence": "high", "reason": "test"} for i in range(1, items + 1)]
        return httpx.Response(200, json={"model": body["model"], "choices": [
            {"message": {"role": "assistant", "content": json.dumps({"results": results})}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20}})

    async def fake_api(method, path, json=None, timeout=10):
        return {"type": "api_key", "data": {"api_key": "sk-test"}}

    async def public_ok(url):
        return None

    monkeypatch.setattr(activities, "_llm_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(activities.api_client, "call", fake_api)
    monkeypatch.setattr(activities, "validate_public_http_url", public_ok)
    return calls


def _request(config, previous=None):
    return {"node": {"id": "c", "type": "classify", "config": {"model": "m", "credential_id": 1,
                                                               "categories": CATEGORIES, **config}},
            "input": previous, "run_input": {"message": "My parcel is 5 days late"}, "run": {"workflow_id": "wf-c"}}


async def test_one_message_is_classified_and_routed(fake_ai):
    out = (await execute_node(_request({"text": "{{ $trigger.message }}"})))["outputs"]["main"]
    assert out["category"] == "delay" and out["route_to"] == "Operations"
    assert out["text"] == "delay -> Operations (high): test"
    assert fake_ai[0]["temperature"] == 0 and fake_ai[0]["response_format"] == {"type": "json_object"}


async def test_a_list_is_classified_in_batches(fake_ai):
    tickets = {"rows": [{"id": i, "body": "parcel late" if i % 3 == 0 else "wrong GST on invoice"} for i in range(30)]}
    result = await execute_node(_request({"text_field": "body"}, tickets))
    out = result["outputs"]["main"]
    assert len(fake_ai) == 2                          # 30 items = 2 AI calls (batches of 25), not 30
    assert out["by_category"] == {"delay": 10, "billing": 20} and len(out["rows"]) == 30
    assert out["rows"][0]["category"] == "delay" and out["rows"][1]["route_to"] == "Accounts"
    assert result["usage"]["llm_calls"] == 2


def test_azure_openai_key_goes_in_the_api_key_header():
    from activities import llm_auth_headers

    assert llm_auth_headers({"provider": "azure_openai"}, "k") == {"api-key": "k"}
    assert llm_auth_headers({}, "k") == {"Authorization": "Bearer k"}  # OpenAI, Groq, Bedrock
