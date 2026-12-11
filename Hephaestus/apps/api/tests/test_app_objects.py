"""Object blocks in apps (ontology slice 3b): tables, record pages and forms on business objects, and actions."""
import pytest

from app.db import SessionLocal
from app.models import MembershipRecord
from app.services import data_sources
from tests.test_api import _headers, _signup
from tests.test_ontology import _publish, _referral_actions, _store_with_referrals


def _definition(**overrides):
    blocks = [
        {"id": "tbl", "type": "object_table", "width": 12, "config": {
            "title": "Referrals", "object_type": "referral", "properties": ["id", "patient", "status"],
            "searchable": True, "page_size": 20, "row_actions": ["close"], **overrides.get("tbl", {})}},
        {"id": "det", "type": "object_detail", "width": 12, "config": {
            "object_type": "referral", "properties": ["id", "status", "note"], "links": ["referral_patient"],
            "actions": ["add_note"], **overrides.get("det", {})}},
        {"id": "frm", "type": "object_form", "width": 12, "config": {
            "object_type": "referral", "action": "new_referral", "title": "New referral", **overrides.get("frm", {})}},
    ]
    rows = [{"id": f"r{i}", "blocks": [b]} for i, b in enumerate(blocks)]
    return {"pages": [{"id": "p1", "title": "Referrals", "path": "referrals", "rows": rows}], "queries": []}


@pytest.fixture
def app_on_objects(client, request):
    owner, ws, sid = _store_with_referrals(client, f"ao{abs(hash(request.node.name)) % 10**8}")
    _publish(client, owner, ws, lambda d: _referral_actions(d, sid, approval=True))
    app = client.post(f"/workspaces/{ws}/apps", json={"name": "Referrals", "slug": f"refs-{ws}"}, headers=_headers(owner)).json()
    r = client.put(f"/apps/{app['id']}", json={"definition": _definition()}, headers=_headers(owner))
    assert r.status_code == 200, r.text
    published = client.post(f"/apps/{app['id']}/publish", json={}, headers=_headers(owner))
    assert published.status_code == 200, published.text
    viewer = _signup(client, f"viewer{ws}@app-objects.test")
    vid = client.get("/auth/me", headers=_headers(viewer)).json()["id"]
    with SessionLocal() as db:
        db.add(MembershipRecord(workspace_id=ws, user_id=vid, role="viewer"))
        db.commit()
    return owner, viewer, ws, sid, app["id"]


def _data(client, token, app_id, block, **body):
    return client.post(f"/apps/{app_id}/blocks/{block}/data", json={"version": "live", **body}, headers=_headers(token))


def _act(client, token, app_id, block, **body):
    return client.post(f"/apps/{app_id}/blocks/{block}/action", json=body, headers=_headers(token))


def test_object_table_with_search(client, app_on_objects):
    _, viewer, _, _, app_id = app_on_objects
    data = _data(client, viewer, app_id, "tbl").json()
    assert data["key"] == "id" and [r["id"] for r in data["rows"]] == [1, 2]
    assert set(data["rows"][0]) == {"id", "patient", "status"}
    assert [a["name"] for a in data["actions"]] == ["close"]
    assert len(_data(client, viewer, app_id, "tbl", search="P-2").json()["rows"]) == 1


def test_object_detail_with_links(client, app_on_objects):
    _, viewer, _, _, app_id = app_on_objects
    r = _data(client, viewer, app_id, "det", key=1)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["record"]["status"] == "open" and set(data["record"]) == {"id", "status", "note"}
    assert data["links"]["referral_patient"]["type"] == "patient"
    assert [a["name"] for a in data["actions"]] == ["add_note"]
    missing = _data(client, viewer, app_id, "det", key="1 or 1=1").json()
    assert missing["record"] is None


def test_actions_from_blocks(client, app_on_objects):
    owner, viewer, ws, sid, app_id = app_on_objects
    noted = _act(client, viewer, app_id, "det", action="add_note", key=1, inputs={"note": "Called"})
    assert noted.status_code == 200 and noted.json()["status"] == "applied"
    closed = _act(client, viewer, app_id, "tbl", action="close", key=2)
    assert closed.status_code == 200 and closed.json()["status"] == "pending"
    created = _act(client, viewer, app_id, "frm", action="new_referral", inputs={"id": 3, "patient": "P-3"})
    assert created.status_code == 200 and created.json()["status"] == "pending"
    assert _act(client, viewer, app_id, "tbl", action="add_note", key=1, inputs={"note": "x"}).status_code == 403
    assert _act(client, viewer, app_id, "det", action="close", key=1).status_code == 403


def test_outsiders_and_drafts(client, app_on_objects):
    owner, viewer, ws, sid, app_id = app_on_objects
    outsider = _signup(client, f"out{ws}@app-objects.test")
    assert _data(client, outsider, app_id, "tbl").status_code in (403, 404)
    assert _act(client, outsider, app_id, "det", action="add_note", key=1, inputs={"note": "x"}).status_code in (403, 404)
    draft = client.post(f"/apps/{app_id}/blocks/tbl/data", json={"version": "draft"}, headers=_headers(viewer))
    assert draft.status_code in (403, 404)


def test_publish_checks_the_ontology(client, app_on_objects):
    owner, _, ws, _, app_id = app_on_objects
    for overrides, word in (({"tbl": {"object_type": "spaceship"}}, "spaceship"),
                            ({"tbl": {"properties": ["id", "warp"]}}, "warp"),
                            ({"det": {"links": ["nope"]}}, "nope"),
                            ({"det": {"actions": ["launch"]}}, "launch"),
                            ({"frm": {"action": "close"}}, "close")):  # an update action can't be a form for new ones
        client.put(f"/apps/{app_id}", json={"definition": _definition(**overrides)}, headers=_headers(owner))
        r = client.post(f"/apps/{app_id}/publish", json={}, headers=_headers(owner))
        assert r.status_code == 422 and word in r.json()["detail"], (overrides, r.text)


def test_search_does_not_look_in_masked_columns(client, app_on_objects):
    owner, viewer, ws, sid, app_id = app_on_objects

    def masked(draft):
        draft = _referral_actions(draft, sid, approval=True)
        draft["types"]["referral"]["properties"]["patient"]["mask"] = "hide"
        return draft
    _publish(client, owner, ws, masked)
    found = _data(client, viewer, app_id, "tbl", search="P-2").json()
    assert found["rows"] == []  # 'patient' is hidden: searching it would reveal its values
