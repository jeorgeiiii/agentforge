"""General Command center: Approvals block, Latest result block, and the one-click template (any industry)."""
from app.db import SessionLocal
from app.models import GraphRecord, RunRecord

from .test_api import _headers, _signup

SIMPLE = {"nodes": [{"id": "start", "type": "start", "config": {}}, {"id": "end", "type": "end", "config": {}}],
          "edges": [{"source": "start", "target": "end"}]}


def _setup(client, prefix):
    owner = _signup(client, f"{prefix}@cc.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    app = client.post(f"/workspaces/{ws}/apps", headers=_headers(owner),
                      json={"name": "Command center", "slug": f"cc-{prefix}", "template": "command_center"})
    assert app.status_code == 201, app.text
    return owner, ws, app.json()


def _blocks(app):
    return {b["type"]: b for page in app["draft"]["pages"] for row in page["rows"] for b in row["blocks"]}


def test_the_template_builds_a_general_command_center(client):
    owner, ws, app = _setup(client, "tpl")
    blocks = _blocks(app)
    assert {"latest_result", "approvals", "task_list", "metric", "agent_chat"} <= set(blocks)
    bad = client.post(f"/workspaces/{ws}/apps", headers=_headers(owner), json={"name": "x", "slug": "x-x", "template": "hospital"})
    assert bad.status_code == 422


def test_approvals_and_latest_result_show_real_data(client):
    owner, ws, app = _setup(client, "data")
    graph = client.post("/graphs", headers=_headers(owner), json={"name": "Morning briefing", "workspace_id": ws,
                                                                  "definition": SIMPLE}).json()["id"]
    with SessionLocal() as db:
        db.add(RunRecord(graph_id=graph, workflow_id="wf-cc-old", status="success", input={}, output={"text": "old"}))
        db.add(RunRecord(graph_id=graph, workflow_id="wf-cc-new", status="success", input={},
                         output={"text": "3 critical labs need you today."}))
        db.add(RunRecord(graph_id=graph, workflow_id="wf-cc-wait", status="paused", input={},
                         state={"waiting_for": {"node_id": "ok", "message": "Send the patient letters?"}}))
        db.commit()
    blocks = _blocks(app)
    data = lambda block_id: client.post(f"/apps/{app['id']}/blocks/{block_id}/data", headers=_headers(owner),
                                        json={"version": "draft"})
    approvals = data(blocks["approvals"]["id"])
    assert approvals.status_code == 200, approvals.text
    [item] = approvals.json()["items"]
    assert item["kind"] == "run" and item["message"] == "Send the patient letters?" and item["node_id"] == "ok"
    # point the latest-result block at the workflow, then read it
    draft = app["draft"]
    for page in draft["pages"]:
        for row in page["rows"]:
            for block in row["blocks"]:
                if block["type"] == "latest_result":
                    block["config"]["agent_id"] = graph
    saved = client.put(f"/apps/{app['id']}", headers=_headers(owner), json={"definition": draft, "name": app["name"]})
    assert saved.status_code == 200, saved.text
    latest = data(blocks["latest_result"]["id"]).json()
    assert latest["text"] == "3 critical labs need you today." and latest["workflow"] == "Morning briefing"


def test_other_workspaces_never_see_my_approvals(client):
    owner, ws, app = _setup(client, "iso")
    rival = _signup(client, "iso-rival@cc.test")
    blocks = _blocks(app)
    r = client.post(f"/apps/{app['id']}/blocks/{blocks['approvals']['id']}/data", headers=_headers(rival), json={})
    assert r.status_code in (403, 404)
