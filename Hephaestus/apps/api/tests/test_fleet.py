"""Agentic OS: fleet view, runs across agents, and the kill switch (PRD R-12, R-18)."""
from app.db import SessionLocal
from app.models import AuditEventRecord, RunRecord

from .test_api import _headers, _signup


def _ws(client, token):
    return client.get("/workspaces", headers=_headers(token)).json()[0]["id"]


def _graph(client, token, ws, name):
    r = client.post("/graphs", json={"name": name, "workspace_id": ws}, headers=_headers(token))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _runs(graph_id, statuses):
    with SessionLocal() as db:
        for i, status in enumerate(statuses):
            db.add(RunRecord(graph_id=graph_id, workflow_id=f"fleet-{graph_id}-{i}-{status}", status=status,
                             input={}, trigger_kind="manual", graph_version=1))
        db.commit()


class FakeTemporal:
    def __init__(self):
        self.started, self.cancelled = [], []

    async def start_workflow(self, name, payload, id, task_queue):
        self.started.append(id)

    def get_workflow_handle(self, workflow_id):
        fake = self

        class Handle:
            async def cancel(self):
                fake.cancelled.append(workflow_id)
        return Handle()


def _fake_temporal(monkeypatch):
    from app.services import runs as run_service
    fake = FakeTemporal()

    async def client():
        return fake
    monkeypatch.setattr(run_service, "get_temporal_client", client)
    return fake


def test_fleet_lists_every_agent_with_health(client):
    token = _signup(client, "fleet-owner@example.com")
    ws = _ws(client, token)
    a, b = _graph(client, token, ws, "Intake"), _graph(client, token, ws, "Billing")
    _runs(a, ["success", "failed", "success", "failed"])
    fleet = client.get(f"/workspaces/{ws}/fleet", headers=_headers(token))
    assert fleet.status_code == 200, fleet.text
    rows = {row["name"]: row for row in fleet.json()["agents"]}
    assert rows["Intake"]["runs_7d"] == 4 and rows["Intake"]["failed_7d"] == 2 and rows["Intake"]["error_rate"] == 0.5
    assert rows["Intake"]["last_run"]["status"] == "failed" and rows["Intake"]["paused"] is False
    assert rows["Billing"]["runs_7d"] == 0 and rows["Billing"]["last_run"] is None
    assert fleet.json()["workspace_paused"] is False


def test_runs_across_agents_newest_first(client):
    token = _signup(client, "fleet-runs@example.com")
    ws = _ws(client, token)
    a, b = _graph(client, token, ws, "One"), _graph(client, token, ws, "Two")
    _runs(a, ["success"])
    _runs(b, ["failed"])
    runs = client.get(f"/workspaces/{ws}/runs", headers=_headers(token)).json()
    assert [r["graph_name"] for r in runs][:2] == ["Two", "One"]
    assert runs[0]["status"] == "failed" and "graph_id" in runs[0]
    other = _signup(client, "fleet-outsider@example.com")
    assert client.get(f"/workspaces/{ws}/runs", headers=_headers(other)).status_code == 403


def test_pausing_an_agent_stops_new_runs_and_cancels_running_ones(client, monkeypatch):
    fake = _fake_temporal(monkeypatch)
    token = _signup(client, "fleet-pause@example.com")
    ws = _ws(client, token)
    gid = _graph(client, token, ws, "Pausable")
    _runs(gid, ["running", "paused", "success"])
    paused = client.post(f"/graphs/{gid}/pause", headers=_headers(token))
    assert paused.status_code == 200, paused.text
    assert paused.json()["paused"] is True and paused.json()["stopped_runs"] == 2
    assert sorted(fake.cancelled) == sorted([f"fleet-{gid}-0-running", f"fleet-{gid}-1-paused"])
    refused = client.post(f"/graphs/{gid}/runs", json={"input": {}}, headers=_headers(token))
    assert refused.status_code == 423 and "paused" in refused.json()["detail"].lower()
    assert client.post(f"/graphs/{gid}/resume", headers=_headers(token)).json()["paused"] is False
    assert client.post(f"/graphs/{gid}/runs", json={"input": {}}, headers=_headers(token)).status_code == 202
    with SessionLocal() as db:
        actions = {e.action for e in db.query(AuditEventRecord).filter(AuditEventRecord.resource_id == str(gid))}
    assert {"graph.pause", "graph.resume"} <= actions


def test_workspace_kill_switch_is_for_owners_and_covers_every_agent(client, monkeypatch):
    _fake_temporal(monkeypatch)
    owner = _signup(client, "fleet-ws-owner@example.com")
    ws = _ws(client, owner)
    gid = _graph(client, owner, ws, "Any agent")
    editor = _signup(client, "fleet-ws-editor@example.com")
    me = client.get("/auth/me", headers=_headers(editor)).json()
    added = client.post(f"/workspaces/{ws}/members", json={"user_id": me["id"], "role": "editor"}, headers=_headers(owner))
    assert added.status_code in (200, 201), added.text
    assert client.post(f"/workspaces/{ws}/pause-agents", headers=_headers(editor)).status_code == 403
    on = client.post(f"/workspaces/{ws}/pause-agents", headers=_headers(owner))
    assert on.status_code == 200 and on.json()["workspace_paused"] is True
    assert client.post(f"/graphs/{gid}/runs", json={"input": {}}, headers=_headers(owner)).status_code == 423
    assert client.get(f"/workspaces/{ws}/fleet", headers=_headers(owner)).json()["workspace_paused"] is True
    assert client.post(f"/workspaces/{ws}/resume-agents", headers=_headers(owner)).json()["workspace_paused"] is False
    assert client.post(f"/graphs/{gid}/runs", json={"input": {}}, headers=_headers(owner)).status_code == 202
