"""Search and Related blocks: the graph (HelixDB copy of the ontology) inside apps, as the viewer, masked."""

import uuid

import pytest

from app.config import get_settings
from app.db import SessionLocal
from app.models import MembershipRecord
from tests.test_api import _headers, _signup
from tests.test_graph_sync import demo, memory_graph  # noqa: F401


def _blocks(**over):
    search = {"title": "Find a referral", "object_type": "referral", "properties": ["id", "reason", "status"],
              "open_page": "referral", **over.get("search", {})}
    related = {"title": "Doctors seen", "object_type": "patient", "path": ["referral_patient", "referral_doctor"],
               "properties": ["id", "name", "specialty"], **over.get("related", {})}
    return {"pages": [
        {"id": "p1", "title": "Find", "path": "find", "rows": [{"blocks": [
            {"id": "srch", "type": "object_search", "width": 12, "config": search}]}]},
        {"id": "p2", "title": "Patient", "path": "patient", "rows": [{"blocks": [
            {"id": "rel", "type": "object_related", "width": 12, "config": related}]}]},
        {"id": "p3", "title": "Referral", "path": "referral", "rows": []}], "queries": []}


def _app(client, owner, ws, definition):
    app = client.post(f"/workspaces/{ws}/apps", json={"name": "Graph", "slug": f"graph-{uuid.uuid4().hex[:8]}"},
                      headers=_headers(owner)).json()
    saved = client.put(f"/apps/{app['id']}", json={"definition": definition}, headers=_headers(owner))
    assert saved.status_code == 200, saved.text
    return app["id"], client.post(f"/apps/{app['id']}/publish", json={}, headers=_headers(owner))


@pytest.fixture
def graph_app(client, demo):  # noqa: F811
    owner, _, ws, _, _ = demo
    app_id, published = _app(client, owner, ws, _blocks())
    assert published.status_code == 200, published.text
    viewer = _signup(client, f"gv{ws}@graph-blocks.test")
    vid = client.get("/auth/me", headers=_headers(viewer)).json()["id"]
    with SessionLocal() as db:
        db.add(MembershipRecord(workspace_id=ws, user_id=vid, role="viewer"))
        db.commit()
    return owner, viewer, ws, app_id


def _data(client, token, app_id, block, **body):
    return client.post(f"/apps/{app_id}/blocks/{block}/data", json={"version": "live", **body}, headers=_headers(token))


def test_search_block_finds_by_meaning(client, graph_app):
    _, viewer, _, app_id = graph_app
    data = _data(client, viewer, app_id, "srch", search="chest discomfort").json()
    assert data["rows"][0]["id"] == "R-1" and set(data["rows"][0]) == {"id", "reason", "status"}
    assert data["open_page"] == "referral" and data["key"] == "id"
    assert _data(client, viewer, app_id, "srch").json()["rows"] == []  # no text yet: nothing asked


def test_related_two_and_three_steps(client, graph_app):
    owner, viewer, ws, app_id = graph_app
    data = _data(client, viewer, app_id, "rel", key="P-1").json()
    assert data["type"] == "doctor" and sorted(r["id"] for r in data["rows"]) == ["D-1", "D-2"]
    assert all(len(p) == 3 for p in data["paths"])  # patient -> referral -> doctor
    three = _blocks(related={"path": ["referral_patient", "referral_doctor", "task_doctor"],
                             "properties": ["id", "title"]})
    app2, published = _app(client, owner, ws, {**three, "pages": three["pages"]})
    assert published.status_code == 200, published.text
    tasks = _data(client, owner, app2, "rel", key="P-1").json()
    assert tasks["type"] == "task" and sorted(r["id"] for r in tasks["rows"]) == ["T-1", "T-2"]


def test_graph_off_is_a_state(client, graph_app, monkeypatch):
    _, viewer, _, app_id = graph_app
    monkeypatch.setattr(get_settings(), "helix_url", "")
    for block, body in (("srch", {"search": "chest"}), ("rel", {"key": "P-1"})):
        r = _data(client, viewer, app_id, block, **body)
        assert r.status_code == 200 and r.json()["state"] == "graph_off", r.text


def test_masked_columns_stay_masked(client, demo):  # noqa: F811
    owner, _, ws, _, _ = demo
    app_id, published = _app(client, owner, ws, _blocks(
        search={"object_type": "patient", "properties": ["id", "name"], "open_page": "patient"},
        related={"path": ["referral_patient"], "properties": ["id", "reason"]}))
    assert published.status_code == 200, published.text
    rows = _data(client, owner, app_id, "srch", search="Indore").json()["rows"]
    assert rows and rows[0]["name"] == "A.S."  # initials, as the ontology masks it
    assert _data(client, owner, app_id, "srch", search="Asha Sharma").json()["rows"] in ([], rows)  # never matched on the hidden name text alone


def test_publish_checks_the_path(client, demo):  # noqa: F811
    owner, _, ws, _, _ = demo
    _, bad_step = _app(client, owner, ws, _blocks(related={"path": ["referral_patient", "task_doctor"]}))
    assert bad_step.status_code == 422 and "task_doctor" in bad_step.json()["detail"]
    _, bad_prop = _app(client, owner, ws, _blocks(related={"properties": ["id", "reason"]}))
    assert bad_prop.status_code == 422 and "reason" in bad_prop.json()["detail"]
    _, bad_page = _app(client, owner, ws, _blocks(search={"open_page": "nowhere"}))
    assert bad_page.status_code == 422 and "nowhere" in bad_page.json()["detail"]
    _, too_long = _app(client, owner, ws, _blocks(related={"path": ["referral_patient"] * 4}))
    assert too_long.status_code == 422


def test_related_without_a_record(client, graph_app):
    _, viewer, _, app_id = graph_app
    assert _data(client, viewer, app_id, "rel").json()["state"] == "no_record"
    assert _data(client, viewer, app_id, "rel", key="P-404").json()["rows"] == []


def test_search_text_rules(client, graph_app):
    _, viewer, _, app_id = graph_app
    short = _data(client, viewer, app_id, "srch", search="c")
    assert short.status_code == 200 and short.json()["rows"] == [] and "2" in short.json()["message"]


def test_outsider_refused(client, graph_app):
    _, _, _, app_id = graph_app
    outsider = _signup(client, f"out{app_id}@graph-blocks.test")
    assert _data(client, outsider, app_id, "srch", search="chest").status_code in (403, 404)


@pytest.mark.parametrize("status, message, state", [
    (502, "The graph database refused a request.", "graph_off"),
    (409, "The graph database is busy; try again.", "graph_off"),
])
def test_other_graph_trouble_is_a_calm_state_too(client, graph_app, memory_graph, monkeypatch, status, message, state):  # noqa: F811
    from app.services.common import ServiceError

    _, viewer, _, app_id = graph_app

    def fail(*_a, **_k):
        raise ServiceError(message, status)

    monkeypatch.setattr(memory_graph, "similar", fail)
    monkeypatch.setattr(memory_graph, "neighbours", fail)
    for block, body in (("srch", {"search": "chest"}), ("rel", {"key": "P-1"})):
        data = _data(client, viewer, app_id, block, **body).json()
        assert data["state"] == state and "privacy" not in data["message"], data


def test_too_long_search_text_is_a_message(client, graph_app):
    _, viewer, _, app_id = graph_app
    long = _data(client, viewer, app_id, "srch", search="x" * 600)
    assert long.status_code == 200 and long.json()["rows"] == [] and "too long" in long.json()["message"]


def test_a_stray_path_on_other_blocks_is_ignored(client, demo):  # noqa: F811
    owner, _, ws, _, _ = demo
    definition = _blocks()
    definition["pages"][0]["rows"].append({"blocks": []})
    definition["pages"][0]["rows"][1]["blocks"].append({"id": "tbl", "type": "object_table", "width": 12, "config": {
        "object_type": "referral", "properties": ["id"], "path": ["nonsense"]}})
    app_id, published = _app(client, owner, ws, definition)
    assert published.status_code == 200, published.text
    assert _data(client, owner, app_id, "tbl").status_code == 200
