"""Graph routes (HelixDB slice, task 5): status, Sync now and Explore."""
import uuid

from app.config import get_settings
from app.db import SessionLocal
from app.models import AuditEventRecord, MembershipRecord
from tests.test_api import _headers, _signup
from tests.test_graph_sync import demo, memory_graph  # noqa: F401


def _member(client, ws, role):
    token = _signup(client, f"{role}{uuid.uuid4().hex[:8]}@graph-routes.test")
    uid = client.get("/auth/me", headers=_headers(token)).json()["id"]
    with SessionLocal() as db:
        db.add(MembershipRecord(workspace_id=ws, user_id=uid, role=role))
        db.commit()
    return token


def test_status(client, demo):
    owner, _, ws, _, _ = demo
    viewer = _member(client, ws, "viewer")
    r = client.get(f"/workspaces/{ws}/ontology/graph/status", headers=_headers(viewer))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["enabled"] is True and body["status"] == "done" and body["counts"]["referral"] == 3


def test_status_when_off(client, demo, monkeypatch):
    owner, _, ws, _, _ = demo
    monkeypatch.setattr(get_settings(), "helix_url", "")
    body = client.get(f"/workspaces/{ws}/ontology/graph/status", headers=_headers(owner)).json()
    assert body["enabled"] is False


def test_sync_now_is_for_owners(client, demo, memory_graph):
    owner, _, ws, _, _ = demo
    editor = _member(client, ws, "editor")
    assert client.post(f"/workspaces/{ws}/ontology/graph/sync", headers=_headers(editor)).status_code == 403
    memory_graph.ran.clear()
    r = client.post(f"/workspaces/{ws}/ontology/graph/sync", headers=_headers(owner))
    assert r.status_code == 202 and memory_graph.ran == [ws]


def test_explore_by_key_shows_neighbours_both_ways(client, demo):
    owner, _, ws, _, _ = demo
    viewer = _member(client, ws, "viewer")
    r = client.post(f"/workspaces/{ws}/ontology/graph/explore", json={"type": "referral", "key": "R-1"},
                    headers=_headers(viewer))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["record"]["id"] == "R-1"
    assert [x["id"] for x in body["links"]["referral_patient"]["rows"]] == ["P-1"]
    assert body["links"]["referral_patient"]["rows"][0]["name"] == "A.S."  # masked
    assert body["links"]["referral_doctor"]["type"] == "doctor"
    doctor = client.post(f"/workspaces/{ws}/ontology/graph/explore", json={"type": "doctor", "key": "D-1"},
                         headers=_headers(viewer)).json()
    assert sorted(x["id"] for x in doctor["links"]["referral_doctor"]["rows"]) == ["R-1", "R-3"]
    assert doctor["links"]["referral_doctor"]["direction"] == "in"
    with SessionLocal() as db:
        assert db.query(AuditEventRecord).filter_by(workspace_id=ws, action="ontology.explore").count() == 2


def test_explore_by_text(client, demo):
    owner, _, ws, _, _ = demo
    r = client.post(f"/workspaces/{ws}/ontology/graph/explore", json={"type": "referral", "text": "angina chest"},
                    headers=_headers(owner))
    assert r.status_code == 200 and r.json()["rows"][0]["id"] == "R-1"


def test_explore_bad_requests_and_off(client, demo, monkeypatch):
    owner, _, ws, _, _ = demo
    assert client.post(f"/workspaces/{ws}/ontology/graph/explore", json={"type": "referral"},
                       headers=_headers(owner)).status_code == 422
    assert client.post(f"/workspaces/{ws}/ontology/graph/explore", json={"type": "nope", "key": "x"},
                       headers=_headers(owner)).status_code == 422
    monkeypatch.setattr(get_settings(), "helix_url", "")
    r = client.post(f"/workspaces/{ws}/ontology/graph/explore", json={"type": "referral", "key": "R-1"},
                    headers=_headers(owner))
    assert r.status_code == 503


def test_outsiders_are_refused(client, demo):
    _, _, ws, _, _ = demo
    outsider = _signup(client, f"out{uuid.uuid4().hex[:8]}@graph-routes.test")
    for method, path in (("get", "status"), ("post", "sync"), ("post", "explore")):
        r = client.request(method.upper(), f"/workspaces/{ws}/ontology/graph/{path}",
                           json={"type": "referral", "key": "R-1"} if path == "explore" else None,
                           headers=_headers(outsider))
        assert r.status_code in (403, 404), (path, r.status_code)


def test_explore_marks_types_whose_key_is_masked(client, demo):
    from tests.test_graph_sync import demo_definition, publish
    owner, _, ws, main, _ = demo
    definition = demo_definition(main)
    definition["types"]["patient"]["properties"]["id"]["mask"] = "hide"
    publish(client, owner, ws, definition)
    body = client.post(f"/workspaces/{ws}/ontology/graph/explore", json={"type": "referral", "key": "R-1"},
                       headers=_headers(owner)).json()
    assert body["keys_masked"] == ["patient"]
    assert "P-1" not in str(body["links"]["referral_patient"])
