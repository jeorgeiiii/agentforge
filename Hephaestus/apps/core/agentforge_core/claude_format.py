"""Claude message format (platform gap 8a), shared by the worker and the API.

Translates the platform's OpenAI-style chat bodies to Claude Messages API parameters and back. Pure: no network.
See apps/worker/claude_adapter.py for the rules (system prompt, tool results, unchanged content blocks,
server-side refusal fallback).
"""

from __future__ import annotations

import json
from typing import Any

DEFAULT_MODEL = "claude-opus-5-5"
DEFAULT_MAX_TOKENS = 16000          # non-streaming: stays under SDK HTTP timeouts
MAX_TOKENS_CAP = 32000
FALLBACK_BETA = "server-side-fallback-2026-07-01"
FALLBACK_MODELS = ("claude-opus-5-5", "claude-sonnet-5-5", "claude-opus-5", "claude-fable-5-2", "claude-fable-5-1",
                   "claude-fable-5")
JSON_ONLY = "Reply with one valid JSON object only - no text before or after it."
STOP_REASONS = {"end_turn": "stop", "tool_use": "tool_calls", "max_tokens": "length", "stop_sequence": "stop",
                "pause_turn": "stop", "refusal": "refusal"}


def is_claude_key(data: dict[str, Any]) -> bool:
    provider = str(data.get("provider") or "").lower()
    key = str(data.get("api_key") or "")
    # an Anthropic key (sk-ant-...) saved without provider/base_url is still a Claude key
    return provider == "anthropic" or "api.anthropic.com" in str(data.get("base_url") or "") \
        or (key.startswith("sk-ant-") and not data.get("base_url"))


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):   # OpenAI-style content parts
        return "\n".join(str(p.get("text") or "") for p in content if isinstance(p, dict) and p.get("type") == "text")
    return "" if content is None else str(content)


def to_claude(body: dict[str, Any]) -> dict[str, Any]:
    """OpenAI-style chat-completions body -> keyword arguments for client.beta.messages.create."""
    system_parts: list[str] = []
    messages: list[dict[str, Any]] = []
    pending_results: list[dict[str, Any]] = []

    def flush_results() -> None:
        if pending_results:   # every tool result of one assistant turn goes back in ONE user message
            messages.append({"role": "user", "content": list(pending_results)})
            pending_results.clear()

    for message in body.get("messages") or []:
        role = message.get("role")
        if role == "system":
            text = _text(message.get("content")).strip()
            if text:
                system_parts.append(text)
            continue
        if role == "tool":
            pending_results.append({"type": "tool_result", "tool_use_id": str(message.get("tool_call_id") or ""),
                                    "content": _text(message.get("content")) or "(no result)"})
            continue
        flush_results()
        if role == "assistant":
            if message.get("_anthropic_content"):
                messages.append({"role": "assistant", "content": message["_anthropic_content"]})   # unchanged
                continue
            blocks: list[dict[str, Any]] = []
            text = _text(message.get("content")).strip()
            if text:
                blocks.append({"type": "text", "text": text})
            for call in message.get("tool_calls") or []:
                function = call.get("function") or {}
                try:
                    arguments = json.loads(function.get("arguments") or "{}")
                except (TypeError, ValueError):
                    arguments = {}
                blocks.append({"type": "tool_use", "id": str(call.get("id") or ""), "name": function.get("name") or "",
                               "input": arguments if isinstance(arguments, dict) else {}})
            if blocks:
                messages.append({"role": "assistant", "content": blocks})
            continue
        text = _text(message.get("content"))
        messages.append({"role": "user", "content": text if text.strip() else "(empty)"})
    flush_results()
    if not messages or messages[0]["role"] != "user":   # Claude conversations start with the user
        messages.insert(0, {"role": "user", "content": "(start)"})

    response_format = body.get("response_format") or {}
    if isinstance(response_format, dict) and response_format.get("type") in ("json_object", "json_schema"):
        system_parts.append(JSON_ONLY)
    model = str(body.get("model") or DEFAULT_MODEL)
    try:
        max_tokens = int(body.get("max_tokens") or DEFAULT_MAX_TOKENS)
    except (TypeError, ValueError):
        max_tokens = DEFAULT_MAX_TOKENS
    params: dict[str, Any] = {"model": model, "max_tokens": max(1, min(max_tokens, MAX_TOKENS_CAP)), "messages": messages}
    if system_parts:
        params["system"] = "\n\n".join(system_parts)
    tools = []
    for tool in body.get("tools") or []:
        function = tool.get("function") if isinstance(tool, dict) else None
        if isinstance(function, dict) and function.get("name"):
            tools.append({"name": function["name"], "description": str(function.get("description") or "")[:4000],
                          "input_schema": function.get("parameters") or {"type": "object", "properties": {}}})
    if tools:
        params["tools"] = tools
        if body.get("tool_choice") == "none":
            params["tool_choice"] = {"type": "none"}
        # forced tool choice is rejected by current models; "auto" (the default) is used otherwise
    if model in FALLBACK_MODELS:
        params["betas"] = [FALLBACK_BETA]
        params["fallbacks"] = "default"
    return params


def from_claude(message: dict[str, Any], requested_model: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """A Claude Message (as a dict) -> (OpenAI-style choice, usage)."""
    content = message.get("content") or []
    text = "".join(b.get("text") or "" for b in content if b.get("type") == "text")
    calls = [{"id": b.get("id"), "type": "function",
              "function": {"name": b.get("name"), "arguments": json.dumps(b.get("input") or {})}}
             for b in content if b.get("type") == "tool_use"]
    stop = message.get("stop_reason") or "end_turn"
    if stop == "refusal" and not text.strip():
        details = message.get("stop_details") or {}
        text = ("The AI model declined this request" + (f" ({details.get('category')})" if details.get("category") else "")
                + ". Rephrase it, or ask a person.")
    reply: dict[str, Any] = {"role": "assistant", "content": text, "_anthropic_content": content}
    if calls:
        reply["tool_calls"] = calls
    raw = message.get("usage") or {}
    usage = {"input_tokens": int(raw.get("input_tokens") or 0) + int(raw.get("cache_read_input_tokens") or 0)
             + int(raw.get("cache_creation_input_tokens") or 0),
             "output_tokens": int(raw.get("output_tokens") or 0), "llm_calls": 1}
    choice = {"message": reply, "finish_reason": STOP_REASONS.get(stop, "stop"),
              "model": message.get("model") or requested_model}
    return choice, usage
