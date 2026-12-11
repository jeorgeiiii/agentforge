"""Native Claude for the API's own AI features (platform gap 8a): the editor assistant and "Improve names with AI".

Those features speak OpenAI-style chat completions (the web editor reads that shape). For Claude this module calls
the official Anthropic SDK and answers in the SAME shape - plain JSON or an SSE stream of `choices[0].delta.content`
chunks ending with a usage chunk and `data: [DONE]` - so nothing in the web app changes. The translation itself is
shared with the worker (agentforge_core.claude_format).
"""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from typing import Any

from agentforge_core.claude_format import from_claude, to_claude

PROVIDER = "anthropic"   # the marker hephaestus._provider() returns instead of a URL
DEFAULT_ROOT = "https://api.anthropic.com"


def _root(base_url: str | None) -> str | None:
    root = (base_url or "").rstrip("/")
    root = root[:-3] if root.endswith("/v1") else root
    return root or None


def openai_response(choice: dict[str, Any], usage: dict[str, Any]) -> dict[str, Any]:
    message = {k: v for k, v in choice["message"].items() if not k.startswith("_")}
    return {"id": f"claude-{int(time.time() * 1000)}", "object": "chat.completion", "model": choice.get("model"),
            "choices": [{"index": 0, "message": message, "finish_reason": choice.get("finish_reason")}],
            "usage": {"prompt_tokens": usage["input_tokens"], "completion_tokens": usage["output_tokens"],
                      "total_tokens": usage["input_tokens"] + usage["output_tokens"]}}


def _error(error: Exception) -> tuple[int, dict[str, Any]]:
    """SDK error -> (HTTP status, OpenAI-style error body); 429 stays 429 so the editor shows its 'busy' message."""
    import anthropic

    if isinstance(error, anthropic.APIStatusError):
        status = error.status_code
    elif isinstance(error, (anthropic.APIConnectionError, anthropic.APITimeoutError)):
        status = 502
    else:
        status = 500
    message = "Claude refused the API key." if status in (401, 403) else f"Claude returned an error: {str(error)[:300]}"
    return status, {"error": {"message": message, "type": type(error).__name__}}


async def complete(api_key: str, payload: dict[str, Any], base_url: str | None = None) -> tuple[int, dict[str, Any]]:
    import anthropic

    params = to_claude(payload)
    client = anthropic.AsyncAnthropic(api_key=api_key, base_url=_root(base_url), max_retries=2, timeout=120.0)
    try:
        message = await client.beta.messages.create(**params)
    except anthropic.AnthropicError as error:
        return _error(error)
    finally:
        await client.close()
    choice, usage = from_claude(message.model_dump(mode="json"), params["model"])
    return 200, openai_response(choice, usage)


def complete_sync(api_key: str, payload: dict[str, Any], base_url: str | None = None) -> tuple[int, dict[str, Any]]:
    """Same as complete(), for synchronous service code (the ontology proposal)."""
    import anthropic

    params = to_claude(payload)
    try:
        with anthropic.Anthropic(api_key=api_key, base_url=_root(base_url), max_retries=2, timeout=120.0) as client:
            message = client.beta.messages.create(**params)
    except anthropic.AnthropicError as error:
        return _error(error)
    choice, usage = from_claude(message.model_dump(mode="json"), params["model"])
    return 200, openai_response(choice, usage)


def _chunk(model: str, delta: dict[str, Any], finish: str | None = None, usage: dict[str, Any] | None = None) -> str:
    body: dict[str, Any] = {"object": "chat.completion.chunk", "model": model,
                            "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
    if usage is not None:
        body["usage"] = usage
    return "data: " + json.dumps(body)


class ClaudeStream:
    """Opened before the HTTP response starts, so an error (bad key, rate limit) is returned as a normal error
    response; then `lines()` yields OpenAI-style SSE lines. `usage` is filled in when the stream ends."""

    def __init__(self, api_key: str, payload: dict[str, Any], base_url: str | None = None):
        import anthropic

        self.params = to_claude(payload)
        self.client = anthropic.AsyncAnthropic(api_key=api_key, base_url=_root(base_url), max_retries=2, timeout=120.0)
        self.manager = None
        self.stream = None
        self.usage: dict[str, Any] | None = None

    async def open(self) -> tuple[int, dict[str, Any]] | None:
        """None when streaming started; otherwise (status, error body) and everything is closed."""
        import anthropic

        try:
            self.manager = self.client.beta.messages.stream(**self.params)
            self.stream = await self.manager.__aenter__()
        except anthropic.AnthropicError as error:
            await self.client.close()
            return _error(error)
        return None

    async def lines(self) -> AsyncIterator[str]:
        model = self.params["model"]
        sent = False
        try:
            async for text in self.stream.text_stream:
                if text:
                    sent = True
                    yield _chunk(model, {"role": "assistant", "content": text})
            final = (await self.stream.get_final_message()).model_dump(mode="json")
            choice, usage = from_claude(final, model)
            if not sent and choice["message"]["content"]:   # e.g. a refusal: say so instead of an empty answer
                yield _chunk(model, {"role": "assistant", "content": choice["message"]["content"]})
            self.usage = {"prompt_tokens": usage["input_tokens"], "completion_tokens": usage["output_tokens"],
                          "total_tokens": usage["input_tokens"] + usage["output_tokens"]}
            yield _chunk(model, {}, choice["finish_reason"], self.usage)
            yield "data: [DONE]"
        finally:
            await self.manager.__aexit__(None, None, None)
            await self.client.close()
