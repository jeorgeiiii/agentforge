"""Minimal MCP client over Streamable HTTP (platform gap 8b) - JSON-RPC 2.0 on one POST endpoint.

  initialize -> notifications/initialized -> tools/list | tools/call
Responses may be plain JSON or an SSE stream (text/event-stream): both are read. The server's Mcp-Session-Id is sent
back on every later request. The URL must be https on a public address, unless the admin approved it in
MCP_PRIVATE_SERVERS (agentforge_core/model_hosts.is_private_model). Results are capped (MAX_RESULT_BYTES).
"""

from __future__ import annotations

import itertools
import json
import os
from typing import Any

import httpx

from agentforge_core.model_hosts import is_private_model

PROTOCOL_VERSION = "2025-06-18"
MAX_RESULT_BYTES = 256_000
TIMEOUT = httpx.Timeout(60.0, connect=10.0)


class McpError(RuntimeError):
    pass


async def _check_url(url: str) -> None:
    from ssrf import validate_public_http_url

    if is_private_model(url, os.getenv("MCP_PRIVATE_SERVERS", "")):
        return
    if not url.startswith("https://"):
        raise McpError("MCP servers must use https (or be approved by the admin in MCP_PRIVATE_SERVERS).")
    try:
        await validate_public_http_url(url)
    except ValueError as error:
        raise McpError(f"This MCP server address is not allowed: {error}") from error


def _parse(response: httpx.Response, request_id: int) -> dict[str, Any]:
    if len(response.content) > MAX_RESULT_BYTES:
        raise McpError("The MCP server's answer is too large (over 256 KB).")
    kind = response.headers.get("content-type", "")
    messages: list[Any] = []
    if "text/event-stream" in kind:
        for line in response.text.splitlines():
            if line.startswith("data:"):
                try:
                    messages.append(json.loads(line[5:].strip()))
                except ValueError:
                    continue
    else:
        try:
            body = response.json()
        except ValueError as error:
            raise McpError("The MCP server did not answer with JSON.") from error
        messages = body if isinstance(body, list) else [body]
    for message in messages:
        if isinstance(message, dict) and message.get("id") == request_id:
            if message.get("error"):
                raise McpError(f"MCP server error: {str((message['error'] or {}).get('message') or message['error'])[:300]}")
            return message.get("result") or {}
    raise McpError("The MCP server gave no answer to the request.")


class McpSession:
    """One short session: open, use, close (nothing stays open between agent steps)."""

    def __init__(self, url: str, token: str | None = None, transport: httpx.AsyncBaseTransport | None = None):
        self.url, self.token, self.transport = url, token, transport
        self.session_id: str | None = None
        self._ids = itertools.count(1)
        self.client: httpx.AsyncClient | None = None

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                   "MCP-Protocol-Version": PROTOCOL_VERSION}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        return headers

    async def _send(self, method: str, params: dict[str, Any] | None = None, notify: bool = False) -> dict[str, Any]:
        assert self.client is not None
        payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method, **({"params": params} if params is not None else {})}
        request_id = None if notify else next(self._ids)
        if request_id is not None:
            payload["id"] = request_id
        try:
            response = await self.client.post(self.url, json=payload, headers=self._headers())
        except httpx.HTTPError as error:
            raise McpError(f"Could not reach the MCP server: {type(error).__name__}") from error
        if response.headers.get("mcp-session-id"):
            self.session_id = response.headers["mcp-session-id"]
        if response.status_code in (401, 403):
            raise McpError("The MCP server refused the saved token.")
        if response.status_code >= 400:
            raise McpError(f"The MCP server returned {response.status_code}.")
        return {} if notify else _parse(response, request_id)

    async def __aenter__(self) -> "McpSession":
        await _check_url(self.url)
        self.client = httpx.AsyncClient(timeout=TIMEOUT, transport=self.transport, follow_redirects=False)
        await self._send("initialize", {"protocolVersion": PROTOCOL_VERSION, "capabilities": {},
                                        "clientInfo": {"name": "Hephaestus", "version": "1"}})
        await self._send("notifications/initialized", notify=True)
        return self

    async def __aexit__(self, *exc: Any) -> None:
        if self.client is not None:
            await self.client.aclose()

    async def list_tools(self) -> list[dict[str, Any]]:
        tools: list[dict[str, Any]] = []
        cursor = None
        for _ in range(10):   # paginated lists, bounded
            result = await self._send("tools/list", {"cursor": cursor} if cursor else {})
            tools += [t for t in result.get("tools") or [] if isinstance(t, dict)]
            cursor = result.get("nextCursor")
            if not cursor:
                break
        return tools

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        result = await self._send("tools/call", {"name": name, "arguments": arguments})
        texts = [str(c.get("text") or "") for c in result.get("content") or [] if isinstance(c, dict) and c.get("type") == "text"]
        return {"text": "\n".join(texts)[:MAX_RESULT_BYTES], "is_error": bool(result.get("isError")),
                **({"structured": result["structuredContent"]} if isinstance(result.get("structuredContent"), dict) else {})}
