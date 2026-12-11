"""MCP connectors (gap 8b) against a fake MCP server: JSON and SSE answers, session id, read-only filter."""
import asyncio
import json

import httpx
import pytest

import mcp_client
from mcp_client import McpError, McpSession

TOOLS = [{"name": "search_contacts", "description": "Find contacts", "annotations": {"readOnlyHint": True},
          "inputSchema": {"type": "object", "properties": {"q": {"type": "string"}}}},
         {"name": "delete_contact", "annotations": {"destructiveHint": True}}]


def fake_server(sse=False):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append({"method": body.get("method"), "session": request.headers.get("mcp-session-id"),
                     "auth": request.headers.get("authorization")})
        if "id" not in body:                                   # a notification
            return httpx.Response(202)
        if body["method"] == "initialize":
            result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}}
        elif body["method"] == "tools/list":
            result = {"tools": TOOLS}
        elif body["method"] == "tools/call":
            result = {"content": [{"type": "text", "text": f"Found Asha for {body['params']['arguments'].get('q')}"}]}
        else:
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "error": {"message": "nope"}})
        message = {"jsonrpc": "2.0", "id": body["id"], "result": result}
        headers = {"mcp-session-id": "sess-1"}
        if sse:
            return httpx.Response(200, text=f"event: message\ndata: {json.dumps(message)}\n\n",
                                  headers={**headers, "content-type": "text/event-stream"})
        return httpx.Response(200, json=message, headers=headers)
    return httpx.MockTransport(handler), seen


@pytest.fixture(autouse=True)
def approved(monkeypatch):
    monkeypatch.setenv("MCP_PRIVATE_SERVERS", "http://mcp.test/mcp")


@pytest.mark.parametrize("sse", [False, True])
def test_list_and_call_over_json_and_sse(sse):
    transport, seen = fake_server(sse)

    async def go():
        async with McpSession("http://mcp.test/mcp", "tok", transport) as session:
            tools = await session.list_tools()
            result = await session.call_tool("search_contacts", {"q": "Asha"})
        return tools, result
    tools, result = asyncio.run(go())
    assert [t["name"] for t in tools] == ["search_contacts", "delete_contact"]
    assert result == {"text": "Found Asha for Asha", "is_error": False}
    assert [s["method"] for s in seen] == ["initialize", "notifications/initialized", "tools/list", "tools/call"]
    assert seen[0]["session"] is None and all(s["session"] == "sess-1" for s in seen[1:])   # session id sent back
    assert all(s["auth"] == "Bearer tok" for s in seen)


def test_unapproved_or_plain_http_servers_are_refused(monkeypatch):
    monkeypatch.setenv("MCP_PRIVATE_SERVERS", "")
    with pytest.raises(McpError, match="https"):
        asyncio.run(McpSession("http://mcp.test/mcp").__aenter__())
    with pytest.raises(McpError, match="not allowed"):
        asyncio.run(McpSession("https://127.0.0.1/mcp").__aenter__())


def test_the_agent_gets_only_read_only_tools(monkeypatch):
    import activities

    transport, _ = fake_server()

    async def credential(credential_id, workflow_id):
        return {"data": {"url": "http://mcp.test/mcp", "token": "tok"}}
    monkeypatch.setattr(activities, "fetch_credential", credential)
    monkeypatch.setattr(mcp_client, "McpSession", lambda url, token=None: McpSession(url, token, transport))
    listed = asyncio.run(activities.mcp_list_tools.__wrapped__({"workflow_id": "wf", "tools": [
        {"name": "crm", "config": {"credential_id": 4}}]}) if hasattr(activities.mcp_list_tools, "__wrapped__")
        else activities.mcp_list_tools({"workflow_id": "wf", "tools": [{"name": "crm", "config": {"credential_id": 4}}]}))
    assert [f["name"] for f in listed["functions"]] == ["crm__search_contacts"]
    assert listed["functions"][0]["node"] == {"type": "mcp", "config": {"credential_id": 4, "tool": "search_contacts"}}
    assert listed["functions"][0]["parameters"]["properties"] == {"q": {"type": "string"}}
    assert any("delete_contact" in n and "agents only read" in n for n in listed["notes"])


def test_server_errors_are_clear():
    transport, _ = fake_server()

    async def go():
        async with McpSession("http://mcp.test/mcp", None, transport) as session:
            await session._send("resources/list")
    with pytest.raises(McpError, match="nope"):
        asyncio.run(go())
