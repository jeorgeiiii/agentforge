"""Permission catalog and can() (PRD I-01, I-02); ownership, visibility and sharing (PRD V-01 to V-08)."""
from app.config import get_settings
from app.db import SessionLocal
from app.models import AuditEventRecord
from app.services import permissions

from .test_api import _headers, _signup


def _team(client, prefix, *roles):
    """An owner plus one member per role. Returns (workspace id, owner token, {role: (token, user id)})."""
    owner = _signup(client, f"{prefix}-owner@example.com")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    people = {}
    for role in roles:
        token = _signup(client, f"{prefix}-{role}@example.com")
        uid = client.get("/auth/me", headers=_headers(token)).json()["id"]
        r = client.post(f"/workspaces/{ws}/members", json={"user_id": uid, "role": role}, headers=_headers(owner))
        assert r.status_code in (200, 201), r.text
        people[role] = (token, uid)
    return ws, owner, people


def _graph(client, token, ws, name="Agent"):
    r = client.post("/graphs", json={"name": name, "workspace_id": ws}, headers=_headers(token))
    assert r.status_code == 201, r.text
    return r.json()


def _actions(ws, prefix):
    with SessionLocal() as db:
        return [e.action for e in db.query(AuditEventRecord).filter(AuditEventRecord.workspace_id == ws)
                if e.action.startswith(prefix)]


def test_catalog_keys_follow_module_feature_action_and_owners_hold_everything():
    keys = [p.key for p in permissions.CATALOG]
    assert len(keys) == len(set(keys))
    assert all(len(k.split(".")) == 3 and k.split(".")[0] in ("build", "operate", "apps", "admin") for k in keys)
    assert all(permissions.role_has(None, "owner", k) for k in keys)
    assert not permissions.role_has(None, "viewer", "build.agents.edit")
    assert permissions.role_has(None, "executive", "admin.dashboard.view")
    assert not permissions.role_has(None, "executive", "build.agents.view")


def test_matrix_is_readable_by_members_and_editable_only_by_owners(client):
    ws, owner, people = _team(client, "perm-matrix", "editor", "viewer")
    editor, _ = people["editor"]
    view = client.get(f"/workspaces/{ws}/permissions", headers=_headers(editor)).json()
    assert view["my_role"] == "editor" and "build.agents.edit" in view["my_permissions"]
    assert "admin.roles.manage" not in view["my_permissions"]

    matrix = view["matrix"]
    matrix["viewer"] = [*matrix["viewer"], "operate.audit.view"]
    assert client.put(f"/workspaces/{ws}/permissions", json={"matrix": matrix}, headers=_headers(editor)).status_code == 403
    saved = client.put(f"/workspaces/{ws}/permissions", json={"matrix": matrix}, headers=_headers(owner))
    assert saved.status_code == 200, saved.text
    viewer, _ = people["viewer"]
    assert client.get(f"/workspaces/{ws}/audit", headers=_headers(viewer)).status_code == 200  # the new grant works
    assert "roles.update" in _actions(ws, "roles.")

    locked = {"viewer": ["admin.members.manage"]}
    assert client.put(f"/workspaces/{ws}/permissions", json={"matrix": locked}, headers=_headers(owner)).status_code == 422
    unknown = {"viewer": ["build.agents.fly"]}
    assert client.put(f"/workspaces/{ws}/permissions", json={"matrix": unknown}, headers=_headers(owner)).status_code == 422


def test_revoking_a_key_takes_effect_immediately(client):
    ws, owner, people = _team(client, "perm-revoke", "editor")
    editor, _ = people["editor"]
    assert client.post("/graphs", json={"name": "Before", "workspace_id": ws}, headers=_headers(editor)).status_code == 201
    matrix = client.get(f"/workspaces/{ws}/permissions", headers=_headers(owner)).json()["matrix"]
    matrix["editor"] = [k for k in matrix["editor"] if k != "build.agents.create"]
    assert client.put(f"/workspaces/{ws}/permissions", json={"matrix": matrix}, headers=_headers(owner)).status_code == 200
    assert client.post("/graphs", json={"name": "After", "workspace_id": ws}, headers=_headers(editor)).status_code == 403


def test_executive_viewer_sees_no_agents(client):
    ws, owner, people = _team(client, "perm-exec", "executive")
    _graph(client, owner, ws)
    exec_token, _ = people["executive"]
    assert client.get(f"/graphs?workspace_id={ws}", headers=_headers(exec_token)).status_code == 403
    view = client.get(f"/workspaces/{ws}/permissions", headers=_headers(exec_token)).json()
    assert view["my_permissions"] == ["admin.dashboard.view"]


def test_every_agent_has_an_owner_and_private_agents_stay_private(client):
    ws, owner, people = _team(client, "perm-private", "editor", "viewer")
    editor, editor_id = people["editor"]
    viewer, viewer_id = people["viewer"]
    agent = _graph(client, editor, ws, "Draft intake")
    assert agent["owner_id"] == editor_id and agent["visibility"] == "workspace"
    gid = agent["id"]

    made_private = client.put(f"/graphs/{gid}/sharing", json={"visibility": "private"}, headers=_headers(editor))
    assert made_private.status_code == 200, made_private.text
    assert client.get(f"/graphs/{gid}", headers=_headers(viewer)).status_code == 404
    assert gid not in [g["id"] for g in client.get(f"/graphs?workspace_id={ws}", headers=_headers(viewer)).json()]
    fleet = client.get(f"/workspaces/{ws}/fleet", headers=_headers(viewer)).json()
    assert gid not in [a["id"] for a in fleet["agents"]]
    # Workspace owners still see it (governance and the kill switch) but cannot edit it.
    owner_fleet = {a["id"]: a for a in client.get(f"/workspaces/{ws}/fleet", headers=_headers(owner)).json()["agents"]}
    assert owner_fleet[gid]["my_access"] == "view" and owner_fleet[gid]["owner"]["id"] == editor_id
    body = {"name": "x", "description": "", "definition": agent["definition"]}
    assert client.put(f"/graphs/{gid}", json=body, headers=_headers(owner)).status_code == 403

    shared = client.put(f"/graphs/{gid}/sharing", json={"visibility": "shared",
                        "shares": [{"user_id": viewer_id, "access": "view"}]}, headers=_headers(editor))
    assert shared.status_code == 200 and shared.json()["shares"][0]["access"] == "view"
    assert client.get(f"/graphs/{gid}", headers=_headers(viewer)).status_code == 200
    assert client.put(f"/graphs/{gid}", json=body, headers=_headers(viewer)).status_code == 403  # viewers cannot edit
    assert "graph.share" in _actions(ws, "graph.share")


def test_only_the_owner_can_share_publish_delete_or_transfer(client):
    ws, owner, people = _team(client, "perm-owner", "editor")
    editor, editor_id = people["editor"]
    agent = _graph(client, owner, ws, "Billing")
    gid = agent["id"]
    # Visible to the whole workspace, so the editor can edit ...
    body = {"name": "Billing v2", "description": "", "definition": agent["definition"]}
    assert client.put(f"/graphs/{gid}", json=body, headers=_headers(editor)).status_code == 200
    # ... but not share, publish, delete or transfer.
    assert client.put(f"/graphs/{gid}/sharing", json={"visibility": "private"}, headers=_headers(editor)).status_code == 403
    assert client.post(f"/graphs/{gid}/publish", json={}, headers=_headers(editor)).status_code == 403
    assert client.delete(f"/graphs/{gid}", headers=_headers(editor)).status_code == 403
    assert client.post(f"/graphs/{gid}/transfer", json={"user_id": editor_id}, headers=_headers(editor)).status_code == 403

    moved = client.post(f"/graphs/{gid}/transfer", json={"user_id": editor_id}, headers=_headers(owner))
    assert moved.status_code == 200 and moved.json()["owner_id"] == editor_id
    assert client.post(f"/graphs/{gid}/publish", json={}, headers=_headers(editor)).status_code == 200
    assert client.delete(f"/graphs/{gid}", headers=_headers(editor)).status_code == 204
    assert {"graph.transfer", "graph.publish", "graph.delete"} <= set(_actions(ws, "graph."))


def test_sharing_is_limited_to_workspace_members(client):
    ws, owner, _ = _team(client, "perm-outsider")
    outsider = _signup(client, "perm-outsider-stranger@example.com")
    stranger_id = client.get("/auth/me", headers=_headers(outsider)).json()["id"]
    gid = _graph(client, owner, ws)["id"]
    r = client.put(f"/graphs/{gid}/sharing", json={"visibility": "shared",
                   "shares": [{"user_id": stranger_id, "access": "edit"}]}, headers=_headers(owner))
    assert r.status_code == 422
    assert client.get(f"/graphs/{gid}/sharing", headers=_headers(outsider)).status_code == 404


def test_super_admin_member_can_manage_any_agent(client, monkeypatch):
    ws, owner, people = _team(client, "perm-super", "editor")
    editor, _ = people["editor"]
    gid = _graph(client, owner, ws)["id"]
    monkeypatch.setattr(get_settings(), "agentforge_superadmin_emails", "perm-super-editor@example.com")
    assert client.put(f"/graphs/{gid}/sharing", json={"visibility": "private"}, headers=_headers(editor)).status_code == 200
