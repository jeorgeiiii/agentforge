"""Agent registry and agent cards (PRD R-05)."""
from app.db import SessionLocal
from app.models import AuditEventRecord, CredentialRecord, DataSourceRecord

from .test_api import _headers, _signup

DEFINITION = {
    "nodes": [
        {"id": "start", "type": "start", "config": {}},
        {"id": "read", "type": "database", "config": {"data_source_id": "{ds}", "action": "query",
                                                      "sql": "select * from patients where id = {{ input.patient_id }}"}},
        {"id": "ask", "type": "llm", "config": {"prompt": "Summarise {{ input.reason }} for {{ nodes.read.rows }}",
                                                "model": "claude-sonnet-5-5", "credential_id": "{cred}"}},
        {"id": "ok", "type": "approval", "config": {"message": "Send?"}},
        {"id": "mail", "type": "slack", "config": {"action": "send_message", "channel": "#front-desk", "text": "x",
                                                  "credential_id": "{cred}"}},
        {"id": "end", "type": "end", "config": {}},
    ],
    "edges": [{"source": a, "target": b} for a, b in [("start", "read"), ("read", "ask"), ("ask", "ok"), ("mail", "end")]]
    + [{"source": "ok", "target": "mail", "source_handle": "approved"}],
}


def _setup(client, prefix):
    owner = _signup(client, f"{prefix}-owner@example.com")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    with SessionLocal() as db:
        ds = DataSourceRecord(workspace_id=ws, name="Clinic records", kind="sqlite", encrypted_url="x")
        cred = CredentialRecord(workspace_id=ws, name="Clinic key", type="api_key", encrypted_data="x")
        db.add_all([ds, cred])
        db.commit()
        ds_id = (ds.id, cred.id)
    return owner, ws, ds_id


def _agent(client, token, ws, name, ds_id):
    import json
    definition = json.loads(json.dumps(DEFINITION).replace('"{ds}"', str(ds_id[0])).replace('"{cred}"', str(ds_id[1])))
    r = client.post("/graphs", json={"name": name, "workspace_id": ws, "definition": definition}, headers=_headers(token))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_card_is_read_from_the_definition(client):
    owner, ws, ds_id = _setup(client, "reg-card")
    gid = _agent(client, owner, ws, "Patient intake", ds_id)
    card = client.get(f"/graphs/{gid}/card", headers=_headers(owner))
    assert card.status_code == 200, card.text
    card = card.json()
    assert card["status"] == "draft" and card["owner"]["email"] == "reg-card-owner@example.com"
    assert card["inputs"] == ["patient_id", "reason"]
    assert [m["model"] for m in card["models"]] == ["claude-sonnet-5-5"]
    assert card["human_approval"] is True and card["triggers"] == ["Manual"]
    scope = {e["name"]: e["access"] for e in card["data_scope"]}
    assert scope.get("Slack") == "write"
    assert any(e["kind"] == "database" and e["access"] == "read" for e in card["data_scope"])


def test_registry_lists_published_agents_and_owner_edits_the_card(client):
    owner, ws, ds_id = _setup(client, "reg-list")
    live, draft = _agent(client, owner, ws, "Live agent", ds_id), _agent(client, owner, ws, "Draft agent", ds_id)
    assert client.post(f"/graphs/{live}/publish", json={}, headers=_headers(owner)).status_code == 200
    names = [c["name"] for c in client.get(f"/workspaces/{ws}/registry", headers=_headers(owner)).json()]
    assert names == ["Live agent"]
    everything = client.get(f"/workspaces/{ws}/registry?include_drafts=true", headers=_headers(owner)).json()
    assert {c["name"] for c in everything} == {"Live agent", "Draft agent"}

    body = {"purpose": "Books new patients and checks insurance.",
            "skills": [{"name": "Check insurance", "description": "Looks up eligibility"}], "tags": ["Front desk", "front desk"]}
    saved = client.put(f"/graphs/{live}/card", json=body, headers=_headers(owner))
    assert saved.status_code == 200, saved.text
    assert saved.json()["tags"] == ["front desk"] and saved.json()["skills"][0]["name"] == "Check insurance"
    a2a = client.get(f"/graphs/{live}/card/a2a", headers=_headers(owner)).json()
    assert a2a["description"].startswith("Books") and a2a["skills"][0]["id"] == "check-insurance"
    with SessionLocal() as db:
        assert db.query(AuditEventRecord).filter(AuditEventRecord.action == "graph.card_update").count() >= 1
    too_many = {"skills": [{"name": f"s{i}"} for i in range(13)]}
    assert client.put(f"/graphs/{live}/card", json=too_many, headers=_headers(owner)).status_code == 422


def test_registry_respects_visibility_and_roles(client):
    owner, ws, ds_id = _setup(client, "reg-vis")
    viewer = _signup(client, "reg-vis-viewer@example.com")
    vid = client.get("/auth/me", headers=_headers(viewer)).json()["id"]
    client.post(f"/workspaces/{ws}/members", json={"user_id": vid, "role": "viewer"}, headers=_headers(owner))
    gid = _agent(client, owner, ws, "Secret", ds_id)
    client.post(f"/graphs/{gid}/publish", json={}, headers=_headers(owner))
    assert [c["name"] for c in client.get(f"/workspaces/{ws}/registry", headers=_headers(viewer)).json()] == ["Secret"]
    assert client.put(f"/graphs/{gid}/card", json={"purpose": "x"}, headers=_headers(viewer)).status_code == 403
    client.put(f"/graphs/{gid}/sharing", json={"visibility": "private"}, headers=_headers(owner))
    assert client.get(f"/workspaces/{ws}/registry", headers=_headers(viewer)).json() == []
    assert client.get(f"/graphs/{gid}/card", headers=_headers(viewer)).status_code == 404
    outsider = _signup(client, "reg-vis-outsider@example.com")
    assert client.get(f"/workspaces/{ws}/registry", headers=_headers(outsider)).status_code == 403
