"""Stand-in model for tests and dry runs: answers OpenAI chat-completions requests from a fixed script.

A rule matches on any of: `agent` (the `[agent:<slug>]` marker that starts every demo agent's system prompt),
`system_contains`, `last_role` (user / tool / assistant), `last_contains` (text in the last message). The first
matching rule answers with `content` (text), `json` (an object sent as JSON text) or `tool` + `args` (one tool
call). Nothing matches -> a short neutral "(stub)" text. Same request, same answer - always.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request

AGENT = re.compile(r"\[agent:([a-z0-9_-]+)\]")


def _text(message: dict[str, Any]) -> str:
    content = message.get("content")
    if isinstance(content, list):
        return " ".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
    return str(content or "")


def _matches(rule: dict[str, Any], system: str, last: dict[str, Any]) -> bool:
    agent = AGENT.search(system)
    if "agent" in rule and (not agent or agent.group(1) != rule["agent"]):
        return False
    if "system_contains" in rule and rule["system_contains"].lower() not in system.lower():
        return False
    if "last_role" in rule and last.get("role") != rule["last_role"]:
        return False
    if "last_contains" in rule and rule["last_contains"].lower() not in _text(last).lower():
        return False
    return True


def reply(body: dict[str, Any], rules: list[dict[str, Any]]) -> dict[str, Any]:
    messages = body.get("messages") or []
    system = " ".join(_text(m) for m in messages if m.get("role") == "system")
    last = messages[-1] if messages else {}
    rule = next((r for r in rules if _matches(r, system, last)), None)
    digest = hashlib.sha1(json.dumps(messages, sort_keys=True, default=str).encode()).hexdigest()[:12]
    finish = "stop"
    if rule and "tool" in rule:
        message = {"role": "assistant", "content": None,
                   "tool_calls": [{"id": f"call_{digest}", "type": "function",
                                   "function": {"name": rule["tool"], "arguments": json.dumps(rule.get("args") or {})}}]}
        finish = "tool_calls"
    elif rule and "json" in rule:
        message = {"role": "assistant", "content": json.dumps(rule["json"])}
    elif rule:
        message = {"role": "assistant", "content": rule.get("content", "")}
    else:
        message = {"role": "assistant", "content": "(stub) Nothing scripted for this step."}
    prompt = sum(len(_text(m)) for m in messages) // 4 + 1
    return {"id": f"stub-{digest}", "object": "chat.completion", "model": body.get("model", "stub"),
            "choices": [{"index": 0, "message": message, "finish_reason": finish}],
            "usage": {"prompt_tokens": prompt, "completion_tokens": 8, "total_tokens": prompt + 8}}


def load_rules(path: Path) -> list[dict[str, Any]]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def create_app(script_path: Path) -> FastAPI:
    app = FastAPI(title="Stub model (demo dry runs)")
    rules = load_rules(script_path)

    @app.post("/v1/chat/completions")
    async def completions(request: Request):
        return reply(await request.json(), rules)

    return app


if __name__ == "__main__":
    import argparse

    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument("--script", type=Path, default=Path(__file__).with_name("script.json"))
    parser.add_argument("--port", type=int, default=8091)
    args = parser.parse_args()
    uvicorn.run(create_app(args.script), host="127.0.0.1", port=args.port)
