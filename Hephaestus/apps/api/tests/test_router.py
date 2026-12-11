"""Route to agent: the candidate list (registry, built by code) and the re-check before a routed run starts."""
from app.db import SessionLocal
from app.models import AuditEventRecord, GraphRecord, RunRecord

from .test_api import _headers, _signup

INTERNAL = {"X-Internal-Token": "test-internal-token"}
SIMPLE = {"nodes": [{"id": "start", "type": "start", "config": {}}, {"id": "end", "type": "end", "config": {}}],
          "edges": [{"source": "start", "target": "end"}]}


def _agent(client, token, ws, name, purpose="", tags=(), publish=True):
    gid = client.post("/graphs", json={"name": name, "workspace_id": ws, "definition": SIMPLE},
                      headers=_headers(token)).json()["id"]
    if purpose:
        saved = client.put(f"/graphs/{gid}/card", json={"purpose": purpose, "tags": list(tags)}, headers=_headers(token))
        assert saved.status_code == 200, saved.text
    if publish:
        assert client.post(f"/graphs/{gid}/publish", json={}, headers=_headers(token)).status_code == 200
    return gid


def _front_desk_run(ws, workflow_id):
    with SessionLocal() as db:
        graph = GraphRecord(name="Front desk", definition=SIMPLE, workspace_id=ws)
        db.add(graph)
        db.flush()
        db.add(RunRecord(graph_id=graph.id, workflow_id=workflow_id, status="running", input={}))
        db.commit()
        return graph.id


def _setup(client, prefix):
    owner = _signup(client, f"{prefix}@router.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    agents = {
        "labs": _agent(client, owner, ws, "Lab questions", "Answers lab result questions.", ["clinic"]),
        "brief": _agent(client, owner, ws, "Daily briefing", "Today's schedule and urgent work.", ["clinic"]),
        "finance": _agent(client, owner, ws, "Invoices", "Answers invoice questions.", ["finance"]),
        "draft": _agent(client, owner, ws, "Draft agent", "Not published yet.", ["clinic"], publish=False),
        "nopurpose": _agent(client, owner, ws, "No card"),
        "paused": _agent(client, owner, ws, "Paused agent", "Temporarily off.", ["clinic"]),
    }
    assert client.post(f"/graphs/{agents['paused']}/pause", json={}, headers=_headers(owner)).status_code == 200
    return owner, ws, agents


def _candidates(client, workflow_id, tags=""):
    r = client.get(f"/internal/router/candidates?workflow_id={workflow_id}&tags={tags}", headers=INTERNAL)
    assert r.status_code == 200, r.text
    return {c["name"] for c in r.json()["candidates"]}


def test_candidates_are_only_published_unpaused_agents_of_the_same_workspace_with_a_purpose(client):
    owner, ws, agents = _setup(client, "cands")
    _front_desk_run(ws, "wf-router-cands")
    assert _candidates(client, "wf-router-cands") == {"Lab questions", "Daily briefing", "Invoices"}
    assert _candidates(client, "wf-router-cands", "clinic") == {"Lab questions", "Daily briefing"}
    other = _signup(client, "cands-other@router.test")                     # another company's agents never show
    other_ws = client.get("/workspaces", headers=_headers(other)).json()[0]["id"]
    _agent(client, other, other_ws, "Rival agent", "Answers everything.", ["clinic"])
    assert "Rival agent" not in _candidates(client, "wf-router-cands")
    assert client.get("/internal/router/candidates?workflow_id=wf-router-cands").status_code == 403  # worker only
    assert client.get("/internal/router/candidates?workflow_id=unknown", headers=INTERNAL).status_code == 403


def test_a_listed_pick_gets_a_routed_run_and_an_audit_entry(client):
    owner, ws, agents = _setup(client, "prep")
    _front_desk_run(ws, "wf-router-prep")
    r = client.post("/internal/router/prepare?workflow_id=wf-router-prep", headers=INTERNAL, json={
        "graph_id": agents["labs"], "input": {"question": "critical labs?"}, "depth": 1, "tags": ["clinic"],
        "confidence": "high", "reason": "lab question"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["payload"]["run"]["router_depth"] == 1 and body["payload"]["input"] == {"question": "critical labs?"}
    with SessionLocal() as db:
        child = db.get(RunRecord, body["run_id"])
        assert child.graph_id == agents["labs"] and child.trigger_kind == "router"
        audit = db.query(AuditEventRecord).filter_by(action="run.routed", resource_id=str(body["run_id"])).one()
        assert audit.details["to_graph_id"] == agents["labs"] and audit.details["confidence"] == "high"


def test_picks_outside_the_list_or_too_deep_are_refused(client):
    owner, ws, agents = _setup(client, "refuse")
    _front_desk_run(ws, "wf-router-refuse")
    prepare = lambda **body: client.post("/internal/router/prepare?workflow_id=wf-router-refuse", headers=INTERNAL,
                                         json={"input": {}, "depth": 1, **body})
    for name in ("draft", "nopurpose", "paused"):
        assert prepare(graph_id=agents[name]).status_code == 403, name
    assert prepare(graph_id=agents["finance"], tags=["clinic"]).status_code == 403    # outside this desk's tags
    assert prepare(graph_id=999999).status_code == 403
    assert prepare(graph_id="agent-2").status_code == 403
    assert prepare(graph_id=agents["labs"], depth=3).status_code == 422             # routing loop stopped
