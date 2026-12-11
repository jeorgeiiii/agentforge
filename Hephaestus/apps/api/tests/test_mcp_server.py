"""Hephaestus as an MCP server (POST /mcp/{workspace_id}): sign-in, protocol, which tools a client sees, and runs."""
import json
import uuid

import pytest

from app.db import SessionLocal
from app.models import RunRecord
from app.services import mcp_server
from tests.test_api import _headers, _signup

GRAPH = {
    "nodes": [{"id": "start", "type": "start", "config": {}},
              {"id": "greet", "type": "template", "config": {"template": "Hello {{ $input.name }}"}},
              {"id": "end", "type": "end", "config": {}}],
    "edges": [{"source": "start", "target": "greet"}, {"source": "greet", "target": "end"}],
}


def _rpc(method, params=None, id_=1):
    return {"jsonrpc": "2.0", "id": id_, "method": method, **({"params": params} if params is not None else {})}


@pytest.fixture
def mcp(client, monkeypatch):
    """A workspace owner with an API key, and Temporal replaced by a recorder."""
    from app.services import runs as run_service

    started = []

    class FakeTemporal:
        async def start_workflow(self, name, payload, id, task_queue):
            started.append(payload)

    async def fake_client():
        return FakeTemporal()

    monkeypatch.setattr(run_service, "get_temporal_client", fake_client)
    monkeypatch.setattr(mcp_server, "WAIT_SECONDS", 0)
    token = _signup(client, f"mcp{uuid.uuid4().hex[:8]}@example.com")
    ws = client.get("/workspaces", headers=_headers(token)).json()[0]["id"]
    key = client.post("/auth/api-keys", json={"label": "claude"}, headers=_headers(token)).json()["key"]

    def post(message, *, key_=key, workspace=ws, headers=None):
        h = {**_headers(), **({"Authorization": f"Bearer {key_}"} if key_ else {}), **(headers or {})}
        return client.post(f"/mcp/{workspace}", json=message, headers=h)

    def workflow(name, *, expose, publish=True):
        definition = {**GRAPH, **({"mcp": {"enabled": True, "description": "Says hello."}} if expose else {})}
        graph = client.post("/graphs", json={"name": name, "workspace_id": ws, "definition": definition},
                            headers=_headers(token)).json()
        if publish:
            r = client.post(f"/graphs/{graph['id']}/publish", json={}, headers=_headers(token))
            assert r.status_code == 200, r.text
        return graph

    return {"post": post, "workflow": workflow, "ws": ws, "token": token, "started": started, "client": client}


def test_sign_in_membership_and_origin_are_required(mcp):
    assert mcp["post"](_rpc("ping"), key_=None).status_code == 401
    assert mcp["post"](_rpc("ping"), key_="hpk_not_a_real_key").status_code == 401
    assert mcp["post"](_rpc("ping"), workspace=999999).status_code == 403          # not a member
    assert mcp["post"](_rpc("ping"), headers={"Origin": "https://evil.example"}).status_code == 403
    assert mcp["post"](_rpc("ping")).json()["result"] == {}


def test_protocol_handshake_notifications_and_bad_messages(mcp):
    init = mcp["post"](_rpc("initialize", {"protocolVersion": "2025-03-26", "capabilities": {},
                                          "clientInfo": {"name": "claude", "version": "1"}})).json()["result"]
    assert init["protocolVersion"] == "2025-03-26" and init["capabilities"] == {"tools": {"listChanged": False}}
    assert mcp["post"](_rpc("initialize", {"protocolVersion": "1999-01-01"})).json()["result"]["protocolVersion"] \
        == mcp_server.PROTOCOL_VERSIONS[0]
    assert mcp["post"]({"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202
    assert mcp["post"](_rpc("resources/list")).json()["error"]["code"] == mcp_server.METHOD_NOT_FOUND
    assert mcp["post"]([_rpc("ping")]).status_code == 400                           # no batches
    assert mcp["post"]({"hello": 1}).json()["error"]["code"] == mcp_server.INVALID_REQUEST
    assert mcp["client"].get(f"/mcp/{mcp['ws']}").status_code == 405


def test_only_published_workflows_with_the_switch_on_become_tools(mcp):
    exposed = mcp["workflow"]("Greeter", expose=True)
    mcp["workflow"]("Hidden", expose=False)
    mcp["workflow"]("Draft only", expose=True, publish=False)
    tools = {t["name"]: t for t in mcp["post"](_rpc("tools/list")).json()["result"]["tools"]}
    workflow_tools = [t for t in tools if t not in mcp_server.FIXED_TOOLS]
    assert workflow_tools == [f"run_greeter_{exposed['id']}"]
    tool = tools[f"run_greeter_{exposed['id']}"]
    assert "Says hello." in tool["description"] and "name" in tool["inputSchema"]["properties"]
    assert "get_run_status" in tools
    assert "business_objects" not in tools        # nothing in the Ontology is mapped to a database yet


def test_calling_a_workflow_tool_starts_a_normal_run_and_status_follows_it(mcp):
    graph = mcp["workflow"]("Greeter", expose=True)
    answer = mcp["post"](_rpc("tools/call", {"name": f"run_greeter_{graph['id']}", "arguments": {"name": "Ada"}})).json()
    result = answer["result"]
    assert result["isError"] is False and result["structuredContent"]["status"] in ("running", "queued")
    run_id = result["structuredContent"]["run_id"]
    payload = mcp["started"][0]
    assert payload["input"] == {"name": "Ada"} and payload["run"]["trigger"] == "mcp"
    with SessionLocal() as db:   # the worker finishes the run
        run = db.get(RunRecord, run_id)
        run.status, run.output = "success", "Hello Ada"
        db.commit()
    status = mcp["post"](_rpc("tools/call", {"name": "get_run_status", "arguments": {"run_id": run_id}})).json()
    assert status["result"]["structuredContent"] == {"run_id": run_id, "workflow_id": graph["id"],
                                                     "status": "success", "output": "Hello Ada"}


def test_unknown_tools_and_foreign_runs_are_refused(mcp):
    bad = mcp["post"](_rpc("tools/call", {"name": "run_nothing_1", "arguments": {}})).json()
    assert bad["error"]["code"] == mcp_server.INVALID_PARAMS
    missing = mcp["post"](_rpc("tools/call", {"name": "get_run_status", "arguments": {"run_id": 987654}})).json()
    assert missing["error"]["code"] == mcp_server.INVALID_PARAMS
    other_token = _signup(mcp["client"], f"other{uuid.uuid4().hex[:8]}@example.com")
    other_key = mcp["client"].post("/auth/api-keys", json={"label": "x"}, headers=_headers(other_token)).json()["key"]
    graph = mcp["workflow"]("Greeter", expose=True)
    assert mcp["post"](_rpc("tools/call", {"name": f"run_greeter_{graph['id']}", "arguments": {}}),
                       key_=other_key).status_code == 403          # not a member of this workspace


def test_tool_names_are_safe_and_unique():
    class G:
        id, name = 7, "Monthly invoice check / EU!"
    assert mcp_server.tool_name_for(G, {}) == "run_monthly_invoice_check_eu_7"
    assert mcp_server.tool_name_for(G, {"mcp": {"tool_name": "invoices"}}) == "invoices_7"
    assert mcp_server.input_names({"nodes": [{"config": {"a": "{{ $input.x }} {{ $trigger.y }} {{ $input.x }}"}}]}) \
        == ["x", "y"]


from tests.test_data_sources import company_db  # noqa: E402,F401
from tests.test_objects import published  # noqa: E402,F401


def test_business_objects_tool_is_read_only_and_masked_like_an_agent(client, published):  # noqa: F811
    owner, ws, _ = published
    key = client.post("/auth/api-keys", json={"label": "claude"}, headers=_headers(owner)).json()["key"]

    def post(message):
        return client.post(f"/mcp/{ws}", json=message, headers={**_headers(), "Authorization": f"Bearer {key}"})

    tools = {t["name"]: t for t in post(_rpc("tools/list")).json()["result"]["tools"]}
    assert tools["business_objects"]["annotations"]["readOnlyHint"] is True
    assert set(tools["business_objects"]["inputSchema"]["properties"]["type"]["enum"]) >= {"customer", "loan"}
    found = post(_rpc("tools/call", {"name": "business_objects", "arguments": {
        "action": "get", "type": "customer", "key": 2}})).json()["result"]
    row = found["structuredContent"]["rows"][0]
    assert row["id"] == 2 and row["email"] != "c2@bank.test"            # masked, as an AI agent sees it
    many = post(_rpc("tools/call", {"name": "business_objects", "arguments": {
        "action": "find", "type": "customer", "limit": 5}})).json()["result"]["structuredContent"]
    assert many["row_count"] == 5 and many["truncated"] is True         # says that more exist
    sql = post(_rpc("tools/call", {"name": "business_objects", "arguments": {
        "action": "find", "type": "customer", "filters": [{"property": "id; drop table x", "op": "=", "value": 1}]}}))
    assert sql.json()["result"]["isError"] is True                       # refused, nothing runs


# --- least privilege: limited API keys ---------------------------------------------------------------------------

def _key(mcp, **body):
    r = mcp["client"].post("/auth/api-keys", json={"label": "limited", **body}, headers=_headers(mcp["token"]))
    return r


def test_a_limited_key_opens_only_the_mcp_endpoint_and_only_its_workspace(mcp):
    other_ws = mcp["client"].post("/workspaces", json={"name": "Other"}, headers=_headers(mcp["token"])).json()["id"]
    run_key = _key(mcp, scope="run", workspace_id=mcp["ws"]).json()
    assert run_key["scope"] == "run" and run_key["workspace_id"] == mcp["ws"]
    assert mcp["post"](_rpc("ping"), key_=run_key["key"]).json()["result"] == {}
    assert mcp["post"](_rpc("ping"), key_=run_key["key"], workspace=other_ws).status_code == 403
    # anywhere else in the API the limited key is not a sign-in at all
    assert mcp["client"].post("/auth/api-keys", json={"label": "x"},
                              headers={"Authorization": f"Bearer {run_key['key']}"}).status_code == 401   # can't mint keys
    assert mcp["client"].get("/auth/me", headers={"X-API-Key": run_key["key"]}).status_code == 401


def test_key_limits_are_checked_when_the_key_is_made(mcp):
    assert _key(mcp, scope="admin").status_code == 422
    assert _key(mcp, scope="read", workspace_id=999999).status_code == 403   # not a member there


def test_a_run_key_sees_workflow_tools_and_a_read_key_does_not(mcp):
    graph = mcp["workflow"]("Greeter", expose=True)
    tool = f"run_greeter_{graph['id']}"
    run_key, read_key = _key(mcp, scope="run").json()["key"], _key(mcp, scope="read").json()["key"]
    names = lambda k: {t["name"] for t in mcp["post"](_rpc("tools/list"), key_=k).json()["result"]["tools"]}  # noqa: E731
    assert tool in names(run_key) and "get_run_status" in names(run_key)
    assert tool not in names(read_key) and "get_run_status" in names(read_key)
    refused = mcp["post"](_rpc("tools/call", {"name": tool, "arguments": {"name": "Ada"}}), key_=read_key).json()
    assert "may not use" in json.dumps(refused) and not mcp["started"]   # nothing was run
