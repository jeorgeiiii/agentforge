"""When a model's DAILY limit is used up, the next model listed on the saved key is used (free AI plans)."""

import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import activities  # noqa: E402

pytestmark = pytest.mark.asyncio
DAILY = '{"error":{"message":"Rate limit reached for model `big` on tokens per day (TPD): Limit 200000"}}'


def _setup(monkeypatch, key_data, answers):
    asked = []

    def handler(request):
        model = __import__("json").loads(request.content)["model"]
        asked.append(model)
        status, text = answers[model]
        if status != 200:
            return httpx.Response(status, text=text)
        return httpx.Response(200, json={"choices": [{"message": {"content": text}}], "model": model,
                                         "usage": {"prompt_tokens": 3, "completion_tokens": 1}})

    async def fake_api(method, path, json=None, timeout=10):
        return {"type": "api_key", "data": key_data}

    async def public_ok(url):
        return None

    monkeypatch.setattr(activities, "_llm_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(activities.api_client, "call", fake_api)
    monkeypatch.setattr(activities, "validate_public_http_url", public_ok)
    monkeypatch.setenv("LLM_ALLOWED_HOSTS", "ai.test")  # the test model server (blocks may name only allowed hosts)
    return asked


async def test_daily_limit_moves_to_the_next_model(monkeypatch):
    asked = _setup(monkeypatch, {"api_key": "k", "fallback_models": ["small", "other"]},
                   {"big": (429, DAILY), "small": (429, DAILY), "other": (200, "hello")})
    choice, usage = await activities.chat_completion(1, "https://ai.test/v1", {"model": "big", "messages": []}, "wf")
    assert asked == ["big", "small", "other"] and choice["message"]["content"] == "hello" and choice["model"] == "other"


async def test_a_per_minute_limit_waits_instead_of_switching(monkeypatch):
    asked = _setup(monkeypatch, {"api_key": "k", "fallback_models": ["small"]},
                   {"big": (429, '{"error":{"message":"tokens per minute (TPM): try again in 3s"}}')})
    with pytest.raises(activities.LLMProviderError):  # Temporal retries the same model shortly
        await activities.chat_completion(1, "https://ai.test/v1", {"model": "big", "messages": []}, "wf")
    assert asked == ["big"]


async def test_no_fallbacks_listed_behaves_as_before(monkeypatch):
    asked = _setup(monkeypatch, {"api_key": "k"}, {"big": (429, DAILY)})
    with pytest.raises(activities.LLMProviderError):
        await activities.chat_completion(1, "https://ai.test/v1", {"model": "big", "messages": []}, "wf")
    assert asked == ["big"]
