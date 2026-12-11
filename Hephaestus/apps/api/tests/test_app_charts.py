"""Chart blocks (App builder slice 3, tasks 3 and 4)."""
import uuid

import pytest

from app.db import SessionLocal
from app.models import AuditEventRecord
from app.services import data_stores, store_import
from tests.test_api import _headers
from tests.test_apps import _data, _new_app, _save, _team

COUNTS = (b"department,n,day\nCardiology,7,2026-11-02\nEye,3,2026-11-03\nOrtho,0,2026-11-04\n"
          b"Skin,x,2026-11-05\nNeuro,,2026-11-06\n")


def _chart_def(sid, config, query_sql="select department, n, day from counts", mode="sql", columns=None):
    query = {"id": "q1", "name": "Counts", "data_source_id": sid, "mode": mode, "limit": 500}
    if mode == "sql":
        query["sql"] = query_sql
    else:
        query.update(table="counts", columns=columns or ["department", "n"])
    return {"queries": [query], "pages": [{"id": "p1", "title": "Charts", "path": "charts", "rows": [
        {"id": "r1", "blocks": [{"id": "ch", "type": "chart", "width": 12, "config": config}]}]}]}


def _app(client, config, data=COUNTS, roles=("viewer",), **kwargs):
    ws, owner, people = _team(client, f"ch{uuid.uuid4().hex[:8]}", *roles)
    uid = client.get("/auth/me", headers=_headers(owner)).json()["id"]
    with SessionLocal() as db:
        store = data_stores.provision_duckdb(db, uid, ws, name="Numbers")
        store_import.import_file(db, uid, store.id, filename="c.csv", table="counts", data=data)
        sid = store.id
    app_id = _new_app(client, owner, ws)["id"]
    saved = _save(client, owner, app_id, _chart_def(sid, config, **kwargs))
    assert saved.status_code == 200, saved.text
    published = client.post(f"/apps/{app_id}/publish", headers=_headers(owner))
    return ws, owner, people, app_id, published


QUERY_BAR = {"title": "By department", "kind": "bar", "source": "query", "query_id": "q1", "x": "department", "y": "n"}


def test_query_chart_points(client):
    ws, owner, people, app_id, published = _app(client, QUERY_BAR)
    assert published.status_code == 200, published.text
    body = _data(client, people["viewer"][0], app_id, "ch").json()
    assert [p["x"] for p in body["points"]] == ["Cardiology", "Eye", "Ortho"]
    assert body["x_kind"] == "category" and body["y_label"] == "n"
    by_date = _app(client, {**QUERY_BAR, "x": "day"})
    assert _data(client, by_date[1], by_date[3], "ch").json()["x_kind"] == "time"


def test_small_values_are_hidden(client):
    _, owner, _, app_id, _ = _app(client, QUERY_BAR)
    points = {p["x"]: p for p in _data(client, owner, app_id, "ch").json()["points"]}
    assert points["Eye"] == {"x": "Eye", "y": None, "small": True}
    assert points["Ortho"]["y"] == 0 and points["Cardiology"]["y"] == 7


def test_query_chart_skips_non_numeric_y(client):
    _, owner, _, app_id, _ = _app(client, QUERY_BAR)
    assert _data(client, owner, app_id, "ch").json()["skipped"] == 2


def test_query_chart_caps_at_200(client):
    rows = b"department,n,day\n" + b"".join(f"D{i:03},{i + 10},2026-11-01\n".encode() for i in range(250))
    _, owner, _, app_id, _ = _app(client, QUERY_BAR, data=rows)
    body = _data(client, owner, app_id, "ch").json()
    assert len(body["points"]) == 200 and body["truncated"] is True


def test_query_chart_needs_data_view_and_is_audited(client):
    ws, owner, people, app_id, _ = _app(client, QUERY_BAR)
    viewer = people["viewer"][0]
    assert _data(client, viewer, app_id, "ch").status_code == 200
    with SessionLocal() as db:
        events = db.query(AuditEventRecord).filter_by(workspace_id=ws, action="app.query_run").all()
    assert events and events[-1].details["block_id"] == "ch" and events[-1].details["points"] == 3
    assert "Cardiology" not in str(events[-1].details)
    matrix = client.get(f"/workspaces/{ws}/permissions", headers=_headers(owner)).json()["matrix"]
    matrix["viewer"] = [k for k in matrix["viewer"] if k != "build.data.view"]
    client.put(f"/workspaces/{ws}/permissions", json={"matrix": matrix}, headers=_headers(owner))
    assert _data(client, viewer, app_id, "ch").status_code == 403


def test_publish_checks_chart_columns(client):
    *_, published = _app(client, {**QUERY_BAR, "y": "nope"}, mode="table", columns=["department", "n"])
    assert published.status_code == 422 and "nope" in published.text
    ws, owner, _, app_id, ok = _app(client, {**QUERY_BAR, "y": "nope"})  # SQL: checked when read
    assert ok.status_code == 200
    r = _data(client, owner, app_id, "ch")
    assert r.status_code == 422 and "The query has no column 'nope'." in r.text


@pytest.mark.parametrize("config, problem", [
    ({"kind": "bar", "source": "query", "x": "department", "y": "n"}, "saved query"),
    ({"kind": "bar", "source": "query", "query_id": "q1", "y": "n"}, "x"),
])
def test_publish_refuses_unfinished_charts(client, config, problem):
    *_, published = _app(client, config)
    assert published.status_code == 422


def test_unknown_chart_kind_is_refused_even_in_drafts(client):
    ws, owner, _ = _team(client, f"ch{uuid.uuid4().hex[:8]}")
    app_id = _new_app(client, owner, ws)["id"]
    r = _save(client, owner, app_id, _chart_def(1, {**QUERY_BAR, "kind": "pie"}))
    assert r.status_code == 422


# --- charts on object types (task 4) ---------------------------------------------------------------------------

def _object_chart_app(client, config):
    from tests.test_object_count import _definition, _rows
    from tests.test_graph_sync import publish
    ws, owner, people = _team(client, f"oc{uuid.uuid4().hex[:8]}", "viewer")
    uid = client.get("/auth/me", headers=_headers(owner)).json()["id"]
    with SessionLocal() as db:
        store = data_stores.provision_duckdb(db, uid, ws, name="Front desk")
        store_import.import_file(db, uid, store.id, filename="r.csv", table="refs", data=_rows())
        sid = store.id
    publish(client, owner, ws, _definition(sid))
    app_id = _new_app(client, owner, ws)["id"]
    definition = {"queries": [], "pages": [{"id": "p1", "title": "C", "path": "counts", "rows": [
        {"id": "r1", "blocks": [{"id": "ch", "type": "chart", "width": 12, "config": config}]}]}]}
    assert _save(client, owner, app_id, definition).status_code == 200
    return ws, owner, people, app_id, client.post(f"/apps/{app_id}/publish", headers=_headers(owner))


OBJ = {"title": "Referrals per week", "kind": "bar", "source": "objects", "object_type": "referral",
       "group_by": "sent_on", "bucket": "week"}


def test_object_chart_points_and_small_values(client):
    ws, owner, people, app_id, published = _object_chart_app(client, OBJ)
    assert published.status_code == 200, published.text
    body = _data(client, people["viewer"][0], app_id, "ch").json()
    assert body["x_kind"] == "time" and len(body["points"]) == 4
    assert body["points"][-1]["y"] == 6 and {"y": None, "small": True}.items() <= body["points"][-2].items()
    by_status = _object_chart_app(client, {**OBJ, "group_by": "status", "bucket": "",
                                           "filter_property": "department", "filter_value": "Cardio"})
    points = _data(client, by_status[1], by_status[3], "ch").json()["points"]
    assert {p["x"] for p in points} <= {"open", "closed"}
    with SessionLocal() as db:
        events = db.query(AuditEventRecord).filter_by(workspace_id=ws, action="app.query_run").all()
    assert events and events[-1].details["object_type"] == "referral" and "Patient" not in str(events[-1].details)


@pytest.mark.parametrize("config", [
    {**OBJ, "object_type": "nope"}, {**OBJ, "group_by": "nope"}, {**OBJ, "group_by": "status"},
    {**OBJ, "group_by": "patient", "bucket": ""}, {**OBJ, "filter_property": "nope", "filter_value": "x"},
])
def test_publish_checks_object_charts(client, config):
    *_, published = _object_chart_app(client, config)
    assert published.status_code == 422


# --- final review fixes ---------------------------------------------------------------------------------------

def test_object_chart_needs_data_view(client):
    ws, owner, people, app_id, _ = _object_chart_app(client, OBJ)
    viewer = people["viewer"][0]
    matrix = client.get(f"/workspaces/{ws}/permissions", headers=_headers(owner)).json()["matrix"]
    matrix["viewer"] = [k for k in matrix["viewer"] if k != "build.data.view"]
    client.put(f"/workspaces/{ws}/permissions", json={"matrix": matrix}, headers=_headers(owner))
    assert _data(client, viewer, app_id, "ch").status_code == 403


def test_non_finite_text_y_is_skipped(client):
    data = b"department,n,day\nCardiology,7,2026-11-02\nNan,nan,2026-11-03\nInf,inf,2026-11-04\nBig,1e999,2026-11-05\n"
    _, owner, _, app_id, _ = _app(client, QUERY_BAR, data=data, query_sql="select department, CAST(n AS VARCHAR) n, day from counts")
    r = _data(client, owner, app_id, "ch")
    assert r.status_code == 200, r.text
    assert [p["x"] for p in r.json()["points"]] == ["Cardiology"] and r.json()["skipped"] == 3


def test_fractions_are_not_hidden(client):
    data = b"department,n,day\nCardiology,4.5,2026-11-02\nEye,0.42,2026-11-03\nOrtho,3,2026-11-04\n"
    _, owner, _, app_id, _ = _app(client, QUERY_BAR, data=data)
    points = {p["x"]: p for p in _data(client, owner, app_id, "ch").json()["points"]}
    assert points["Cardiology"]["y"] == 4.5 and points["Eye"]["y"] == 0.42  # rates and averages are not counts
    assert points["Ortho"] == {"x": "Ortho", "y": None, "small": True}


def test_chart_column_case_is_resolved(client):
    _, owner, _, app_id, published = _app(client, {**QUERY_BAR, "x": "DEPARTMENT", "y": "N"}, mode="table",
                                          columns=["department", "n"])
    assert published.status_code == 200, published.text
    r = _data(client, owner, app_id, "ch")
    assert r.status_code == 200, r.text
    assert [p["x"] for p in r.json()["points"]][:1] == ["Cardiology"]
