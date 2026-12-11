"""App builder v1 slice 1: apps, pages, blocks, draft, publish (PRD A-01, A-07)."""
from app.services import permissions


def test_owner_holds_apps_keys_and_viewer_only_views():
    assert permissions.role_has(None, "owner", "apps.apps.publish")
    assert permissions.role_has(None, "viewer", "apps.apps.view")
    assert not permissions.role_has(None, "viewer", "apps.apps.build")
    assert permissions.role_has(None, "editor", "apps.apps.build")
    assert permissions.role_has(None, "editor", "apps.apps.publish")


def test_app_tables_exist():
    from app import models
    assert {"apps", "app_versions", "app_shares"} <= set(models.Base.metadata.tables)


# ----------------------------------------------------------------- Task 2: service and routes
import copy  # noqa: E402

from .test_api import _headers, _signup  # noqa: E402


def _team(client, prefix, *roles):
    owner = _signup(client, f"{prefix}-owner@example.com")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    people = {}
    for role in roles:
        token = _signup(client, f"{prefix}-{role}@example.com")
        uid = client.get("/auth/me", headers=_headers(token)).json()["id"]
        assert client.post(f"/workspaces/{ws}/members", json={"user_id": uid, "role": role},
                           headers=_headers(owner)).status_code in (200, 201)
        people[role] = (token, uid)
    return ws, owner, people


def _new_app(client, token, ws, slug="front-desk", name="Front desk"):
    r = client.post(f"/workspaces/{ws}/apps", json={"name": name, "slug": slug}, headers=_headers(token))
    assert r.status_code == 201, r.text
    return r.json()


def _text_page(text, path="today"):
    return {"pages": [{"id": "p1", "title": "Today", "path": path, "rows": [
        {"id": "r1", "blocks": [{"id": "b1", "type": "text", "width": 12, "config": {"markdown": text}}]}]}],
        "queries": []}


def _save(client, token, app_id, definition):
    return client.put(f"/apps/{app_id}", json={"definition": definition}, headers=_headers(token))


def _live(client, token, ws, slug="front-desk"):
    return client.get(f"/workspaces/{ws}/live-apps/{slug}", headers=_headers(token))


def test_create_save_publish_and_open_live(client):
    ws, owner, _ = _team(client, "app-live")
    app = _new_app(client, owner, ws)
    assert app["published_version"] is None and app["draft"]["pages"][0]["path"]
    assert _save(client, owner, app["id"], _text_page("Hello v1")).status_code == 200
    assert client.post(f"/apps/{app['id']}/publish", headers=_headers(owner)).json()["version"] == 1
    assert _save(client, owner, app["id"], _text_page("Draft only")).status_code == 200
    live = _live(client, owner, ws).json()
    assert live["version"] == 1
    assert live["definition"]["pages"][0]["rows"][0]["blocks"][0]["config"]["markdown"] == "Hello v1"
    assert [a["slug"] for a in client.get(f"/workspaces/{ws}/apps", headers=_headers(owner)).json()] == ["front-desk"]


def test_rollback_creates_new_version(client):
    ws, owner, _ = _team(client, "app-rollback")
    app_id = _new_app(client, owner, ws)["id"]
    for n in (1, 2, 3):
        _save(client, owner, app_id, _text_page(f"v{n}"))
        assert client.post(f"/apps/{app_id}/publish", headers=_headers(owner)).json()["version"] == n
    rolled = client.post(f"/apps/{app_id}/rollback/1", headers=_headers(owner))
    assert rolled.status_code == 200 and rolled.json()["version"] == 4
    assert _live(client, owner, ws).json()["definition"]["pages"][0]["rows"][0]["blocks"][0]["config"]["markdown"] == "v1"
    versions = client.get(f"/apps/{app_id}/versions", headers=_headers(owner)).json()
    assert [v["version"] for v in versions] == [4, 3, 2, 1]


def test_validation_rejects_bad_definitions(client):
    ws, owner, _ = _team(client, "app-valid")
    app_id = _new_app(client, owner, ws)["id"]
    bad_type = _text_page("x"); bad_type["pages"][0]["rows"][0]["blocks"][0]["type"] = "iframe"
    bad_width = _text_page("x"); bad_width["pages"][0]["rows"][0]["blocks"][0]["width"] = 5
    two_pages = _text_page("x"); two_pages["pages"].append({**copy.deepcopy(two_pages["pages"][0]), "id": "p2"})
    for definition, word in ((bad_type, "iframe"), (bad_width, "width"), (two_pages, "path")):
        r = _save(client, owner, app_id, definition)
        assert r.status_code == 422 and word in r.json()["detail"], r.text
    dup = client.post(f"/workspaces/{ws}/apps", json={"name": "Again", "slug": "front-desk"}, headers=_headers(owner))
    assert dup.status_code == 422 and "slug" in dup.json()["detail"]
    bad_slug = client.post(f"/workspaces/{ws}/apps", json={"name": "X", "slug": "Front Desk!"}, headers=_headers(owner))
    assert bad_slug.status_code == 422


def test_unpublished_app_is_not_live(client):
    ws, owner, _ = _team(client, "app-unpub")
    _new_app(client, owner, ws)
    r = _live(client, owner, ws)
    assert r.status_code == 404 and r.json()["detail"] == "This app is not published yet."


def test_only_owner_can_publish_share_delete(client):
    ws, owner, people = _team(client, "app-owner", "editor")
    editor, editor_id = people["editor"]
    app_id = _new_app(client, owner, ws)["id"]
    assert _save(client, editor, app_id, _text_page("by editor")).status_code == 200
    assert client.post(f"/apps/{app_id}/publish", headers=_headers(editor)).status_code == 403
    assert client.put(f"/apps/{app_id}/sharing", json={"visibility": "private"}, headers=_headers(editor)).status_code == 403
    assert client.delete(f"/apps/{app_id}", headers=_headers(editor)).status_code == 403
    assert client.post(f"/apps/{app_id}/transfer", json={"user_id": editor_id}, headers=_headers(owner)).status_code == 200
    assert client.post(f"/apps/{app_id}/publish", headers=_headers(editor)).status_code == 200
    assert client.delete(f"/apps/{app_id}", headers=_headers(editor)).status_code == 204


def test_private_app_hidden_from_viewer(client):
    ws, owner, people = _team(client, "app-private", "viewer")
    viewer, viewer_id = people["viewer"]
    app_id = _new_app(client, owner, ws)["id"]
    _save(client, owner, app_id, _text_page("x"))
    client.post(f"/apps/{app_id}/publish", headers=_headers(owner))
    assert _live(client, viewer, ws).status_code == 200
    assert client.put(f"/apps/{app_id}/sharing", json={"visibility": "private"}, headers=_headers(owner)).status_code == 200
    assert _live(client, viewer, ws).status_code == 404
    assert client.get(f"/workspaces/{ws}/apps", headers=_headers(viewer)).json() == []
    client.put(f"/apps/{app_id}/sharing", json={"visibility": "shared", "shares": [{"user_id": viewer_id, "access": "view"}]},
               headers=_headers(owner))
    assert _live(client, viewer, ws).status_code == 200
    assert client.post(f"/workspaces/{ws}/apps", json={"name": "V", "slug": "v-app"}, headers=_headers(viewer)).status_code == 403


def test_block_types_are_listed(client):
    token = _signup(client, "app-types@example.com")
    types = {t["type"]: t for t in client.get("/app-block-types", headers=_headers(token)).json()}
    assert {"text", "metric", "table", "task_list"} <= set(types)
    assert types["table"]["settings_schema"]["type"] == "object"


# ----------------------------------------------------------------- Task 3: viewer-scoped block data
import sqlite3  # noqa: E402
import tempfile  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.models import AuditEventRecord  # noqa: E402


@pytest.fixture
def clinic_url(monkeypatch):
    monkeypatch.setattr(get_settings(), "data_sources_allow_sqlite", True)
    path = Path(tempfile.mkdtemp()) / "clinic.db"
    with sqlite3.connect(path) as conn:
        conn.execute("create table appointments (id integer primary key, patient text, phone text, slot text)")
        conn.executemany("insert into appointments (patient, phone, slot) values (?, ?, ?)",
                         [(f"Patient {i}", f"555-010{i}", f"09:{i}0") for i in range(1, 6)])
    return f"sqlite:///{path.as_posix()}"


def _clinic_app(client, prefix, url, *roles, mode="table"):
    ws, owner, people = _team(client, prefix, *roles)
    source = client.post(f"/workspaces/{ws}/data-sources", headers=_headers(owner), json={
        "name": "Clinic", "url": url, "description": "Appointments"}).json()
    client.patch(f"/data-sources/{source['id']}", headers=_headers(owner),
                 json={"dictionary": {"masking": {"phone": "last4"}}})
    query = {"id": "q1", "name": "Today", "data_source_id": source["id"], "mode": mode, "table": "appointments",
             "columns": ["patient", "phone", "slot"], "limit": 50}
    if mode == "sql":
        query["sql"] = "select patient, phone, slot from appointments"
    definition = {"pages": [{"id": "p1", "title": "Today", "path": "today", "rows": [{"id": "r1", "blocks": [
        {"id": "tbl", "type": "table", "width": 8, "config": {"query_id": "q1"}},
        {"id": "num", "type": "metric", "width": 4, "config": {"label": "Open tasks", "count": "open_tasks"}}]},
        {"id": "r2", "blocks": [{"id": "tasks", "type": "task_list", "width": 12, "config": {"status": "active"}}]}]}],
        "queries": [query]}
    app_id = _new_app(client, owner, ws)["id"]
    saved = _save(client, owner, app_id, definition)
    assert saved.status_code == 200, saved.text
    assert client.post(f"/apps/{app_id}/publish", headers=_headers(owner)).status_code == 200
    return ws, owner, people, app_id, definition


def _data(client, token, app_id, block, version="live"):
    return client.post(f"/apps/{app_id}/blocks/{block}/data", json={"version": version}, headers=_headers(token))


def test_table_block_returns_rows_for_viewer_with_masking(client, clinic_url):
    ws, owner, people, app_id, _ = _clinic_app(client, "appdata-mask", clinic_url, "viewer")
    viewer, _ = people["viewer"]
    r = _data(client, viewer, app_id, "tbl")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["columns"] == ["patient", "phone", "slot"] and body["row_count"] == 5
    assert body["rows"][0]["phone"] != "555-0101" and body["rows"][0]["phone"].endswith("0101")
    assert _data(client, viewer, app_id, "num").json()["value"] == 0


def test_sql_block_rejects_writes(client, clinic_url):
    ws, owner, _, app_id, definition = _clinic_app(client, "appdata-sql", clinic_url, mode="sql")
    for sql in ("UPDATE appointments SET slot = 'x'", "select 1; delete from appointments",
                "select 1; -- \nupdate appointments set slot='x'"):
        bad = copy.deepcopy(definition)
        bad["queries"][0]["sql"] = sql
        r = _save(client, owner, app_id, bad)
        assert r.status_code == 422, (sql, r.text)
    assert _data(client, owner, app_id, "tbl").status_code == 200


def test_viewer_without_data_permission_gets_403(client, clinic_url):
    ws, owner, people, app_id, _ = _clinic_app(client, "appdata-perm", clinic_url, "viewer")
    viewer, _ = people["viewer"]
    matrix = client.get(f"/workspaces/{ws}/permissions", headers=_headers(owner)).json()["matrix"]
    matrix["viewer"] = [k for k in matrix["viewer"] if k != "build.data.view"]
    client.put(f"/workspaces/{ws}/permissions", json={"matrix": matrix}, headers=_headers(owner))
    r = _data(client, viewer, app_id, "tbl")
    assert r.status_code == 403
    assert _data(client, viewer, app_id, "tasks").status_code == 200  # other blocks still work


def test_draft_data_needs_edit_access(client, clinic_url):
    ws, owner, people, app_id, _ = _clinic_app(client, "appdata-draft", clinic_url, "viewer")
    viewer, _ = people["viewer"]
    assert _data(client, owner, app_id, "tbl", "draft").status_code == 200
    assert _data(client, viewer, app_id, "tbl", "draft").status_code == 403
    assert _data(client, owner, app_id, "missing").status_code == 404


def test_task_list_block_uses_inbox_rules(client, clinic_url):
    ws, owner, _, app_id, _ = _clinic_app(client, "appdata-tasks", clinic_url)
    client.post(f"/workspaces/{ws}/tasks", json={"title": "Call back Patient 3"}, headers=_headers(owner))
    tasks = _data(client, owner, app_id, "tasks").json()["tasks"]
    assert [t["title"] for t in tasks] == ["Call back Patient 3"]
    assert _data(client, owner, app_id, "num").json()["value"] == 1
    outsider = _signup(client, "appdata-tasks-outsider@example.com")
    assert _data(client, outsider, app_id, "tasks").status_code == 404


def test_query_runs_are_audited_without_rows(client, clinic_url):
    ws, owner, _, app_id, _ = _clinic_app(client, "appdata-audit", clinic_url)
    _data(client, owner, app_id, "tbl")
    with SessionLocal() as db:
        events = db.query(AuditEventRecord).filter_by(workspace_id=ws, action="app.query_run").all()
    assert events and events[-1].details["block_id"] == "tbl" and events[-1].details["query_id"] == "q1"
    assert "Patient 1" not in str(events[-1].details)


def test_draft_accepts_unfinished_blocks_but_publish_does_not(client):
    ws, owner, _ = _team(client, "app-unfinished")
    app_id = _new_app(client, owner, ws)["id"]
    unfinished = {"pages": [{"id": "p1", "title": "Today", "path": "today", "rows": [
        {"id": "r1", "blocks": [{"id": "b1", "type": "table", "width": 12, "config": {}}]}]}], "queries": []}
    assert _save(client, owner, app_id, unfinished).status_code == 200
    r = client.post(f"/apps/{app_id}/publish", headers=_headers(owner))
    assert r.status_code == 422 and "query_id" in r.json()["detail"]
    unsafe = copy.deepcopy(unfinished)
    unsafe["queries"] = [{"id": "q1", "name": "Bad", "data_source_id": 1, "mode": "sql", "sql": "delete from x"}]
    assert _save(client, owner, app_id, unsafe).status_code == 422  # safety checks still run on every save


# ----------------------------------------------------------------- final review fixes
def _sql_query(ds_id, sql="select patient from appointments"):
    return {"id": "qs", "name": "Custom", "data_source_id": ds_id, "mode": "sql", "sql": sql, "limit": 10}


def test_sql_queries_need_data_write_in_drafts(client, clinic_url):
    ws, owner, people, app_id, definition = _clinic_app(client, "fix-sqlperm", clinic_url, "editor", "viewer")
    editor, _ = people["editor"]
    matrix = client.get(f"/workspaces/{ws}/permissions", headers=_headers(owner)).json()["matrix"]
    matrix["editor"] = [k for k in matrix["editor"] if k != "build.data.write"]
    client.put(f"/workspaces/{ws}/permissions", json={"matrix": matrix}, headers=_headers(owner))
    with_sql = copy.deepcopy(definition)
    with_sql["queries"].append(_sql_query(definition["queries"][0]["data_source_id"]))
    with_sql["pages"][0]["rows"][0]["blocks"][0]["config"]["query_id"] = "qs"
    assert _save(client, editor, app_id, with_sql).status_code == 403  # an editor without data.write cannot add SQL
    assert _save(client, owner, app_id, with_sql).status_code == 200
    assert _data(client, editor, app_id, "tbl", "draft").status_code == 403  # nor run the draft SQL
    assert _data(client, editor, app_id, "tbl", "live").status_code == 200   # the published table still works


def test_live_app_does_not_send_saved_queries(client, clinic_url):
    ws, owner, people, app_id, _ = _clinic_app(client, "fix-live", clinic_url, "viewer")
    viewer, _ = people["viewer"]
    live = _live(client, viewer, ws).json()
    assert "queries" not in live["definition"] and live["definition"]["pages"]


def test_unfinished_query_does_not_block_draft_saves(client, clinic_url):
    ws, owner, _, app_id, definition = _clinic_app(client, "fix-unfinished", clinic_url)
    draft = copy.deepcopy(definition)
    ds_id = definition["queries"][0]["data_source_id"]
    draft["queries"] += [{"id": "q2", "name": "New", "data_source_id": ds_id, "mode": "table", "columns": []},
                         {"id": "q3", "name": "New SQL", "data_source_id": ds_id, "mode": "sql", "sql": ""}]
    assert _save(client, owner, app_id, draft).status_code == 200
    r = client.post(f"/apps/{app_id}/publish", headers=_headers(owner))
    assert r.status_code == 422 and "table" in r.json()["detail"]


def test_mixed_case_columns_and_publish_checks_the_schema(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "data_sources_allow_sqlite", True)
    path = Path(tempfile.mkdtemp()) / "mixed.db"
    with sqlite3.connect(path) as conn:
        conn.execute('create table Patients (Id integer primary key, FullName text)')
        conn.execute("insert into Patients (FullName) values ('Asha')")
    ws, owner, _ = _team(client, "fix-case")
    ds = client.post(f"/workspaces/{ws}/data-sources", headers=_headers(owner),
                     json={"name": "Mixed", "url": f"sqlite:///{path.as_posix()}", "description": "x"}).json()
    app_id = _new_app(client, owner, ws)["id"]
    good = {"pages": [{"id": "p1", "title": "T", "path": "patients", "rows": [{"id": "r1", "blocks": [
        {"id": "tbl", "type": "table", "width": 12, "config": {"query_id": "q1"}}]}]}],
        "queries": [{"id": "q1", "name": "P", "data_source_id": ds["id"], "mode": "table", "table": "Patients",
                     "columns": ["FullName"], "limit": 10}]}
    assert _save(client, owner, app_id, good).status_code == 200
    assert client.post(f"/apps/{app_id}/publish", headers=_headers(owner)).status_code == 200
    r = _data(client, owner, app_id, "tbl")
    assert r.status_code == 200 and r.json()["rows"] == [{"FullName": "Asha"}]
    bad = copy.deepcopy(good)
    bad["queries"][0]["columns"] = ["Nope"]
    assert _save(client, owner, app_id, bad).status_code == 200
    r = client.post(f"/apps/{app_id}/publish", headers=_headers(owner))
    assert r.status_code == 422 and "Nope" in r.json()["detail"]


def test_write_sql_is_refused_at_run_even_if_stored(client, clinic_url):
    ws, owner, _, app_id, definition = _clinic_app(client, "fix-run", clinic_url)
    from app.models import AppVersionRecord
    with SessionLocal() as db:
        version = db.query(AppVersionRecord).filter_by(app_id=app_id).one()
        hacked = copy.deepcopy(version.definition)
        hacked["queries"][0] = {**hacked["queries"][0], "mode": "sql", "sql": "update appointments set slot = 'x'"}
        version.definition = hacked
        db.commit()
    assert _data(client, owner, app_id, "tbl").status_code == 422


# ================================================================= slice 2: agents inside apps
def test_permission_key_apps_agents_run():
    assert permissions.role_has(None, "viewer", "apps.agents.run")
    assert permissions.role_has(None, "editor", "apps.agents.run")
    assert not permissions.role_has(None, "executive", "apps.agents.run")


def _agent(client, token, ws, name="Intake agent", chat=False):
    start = {"id": "start", "type": "chat_trigger" if chat else "start", "config": {}}
    definition = {"nodes": [start, {"id": "msg", "type": "template",
                                     "config": {"template": "Hello {{ input.patient_name }} about {{ input.reason }}"}},
                            {"id": "end", "type": "end", "config": {}}],
                  "edges": [{"source": "start", "target": "msg"}, {"source": "msg", "target": "end"}]}
    r = client.post("/graphs", json={"name": name, "workspace_id": ws, "definition": definition}, headers=_headers(token))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _form_page(agent_id, block_type="agent_form"):
    return {"pages": [{"id": "p1", "title": "Intake", "path": "intake", "rows": [{"id": "r1", "blocks": [
        {"id": "form", "type": block_type, "width": 12, "config": {"agent_id": agent_id}}]}]}], "queries": []}


def test_agent_blocks_validate_and_publish_needs_a_published_agent(client):
    ws, owner, _ = _team(client, "s2-validate")
    agent_id = _agent(client, owner, ws)
    app_id = _new_app(client, owner, ws)["id"]
    assert _save(client, owner, app_id, _form_page(agent_id)).status_code == 200
    r = client.post(f"/apps/{app_id}/publish", headers=_headers(owner))
    assert r.status_code == 422 and "publish" in r.json()["detail"].lower()
    assert client.post(f"/graphs/{agent_id}/publish", json={}, headers=_headers(owner)).status_code == 200
    assert client.post(f"/apps/{app_id}/publish", headers=_headers(owner)).status_code == 200
    # an agent from another workspace is refused at save
    other, other_ws = _signup(client, "s2-validate-other@example.com"), None
    other_ws = client.get("/workspaces", headers=_headers(other)).json()[0]["id"]
    foreign = _agent(client, other, other_ws, "Foreign")
    assert _save(client, owner, app_id, _form_page(foreign)).status_code == 422
    # chat blocks need a chat trigger in the published agent
    assert _save(client, owner, app_id, _form_page(agent_id, "agent_chat")).status_code == 200
    r = client.post(f"/apps/{app_id}/publish", headers=_headers(owner))
    assert r.status_code == 422 and "chat" in r.json()["detail"].lower()


from .test_fleet import _fake_temporal  # noqa: E402
from app.models import RunRecord  # noqa: E402


def _published_form_app(client, prefix, *roles, chat=False):
    ws, owner, people = _team(client, prefix, *roles)
    agent_id = _agent(client, owner, ws, chat=chat)
    assert client.post(f"/graphs/{agent_id}/publish", json={}, headers=_headers(owner)).status_code == 200
    app_id = _new_app(client, owner, ws)["id"]
    assert _save(client, owner, app_id, _form_page(agent_id, "agent_chat" if chat else "agent_form")).status_code == 200
    assert client.post(f"/apps/{app_id}/publish", headers=_headers(owner)).status_code == 200
    return ws, owner, people, app_id, agent_id


def _start(client, token, app_id, block="form", **body):
    return client.post(f"/apps/{app_id}/blocks/{block}/runs", json={"version": "live", **body}, headers=_headers(token))


def test_form_block_runs_the_published_agent_as_the_viewer(client, monkeypatch):
    fake = _fake_temporal(monkeypatch)
    ws, owner, people, app_id, agent_id = _published_form_app(client, "s2-run", "viewer")
    viewer, viewer_id = people["viewer"]
    info = client.get(f"/apps/{app_id}/blocks/form/agent", headers=_headers(viewer))
    assert info.status_code == 200, info.text
    assert info.json()["inputs"] == ["patient_name", "reason"] and info.json()["agent"]["id"] == agent_id
    started = _start(client, viewer, app_id, input={"patient_name": "Asha", "reason": "cough"})
    assert started.status_code == 202, started.text
    run_id = started.json()["run_id"]
    with SessionLocal() as db:
        run = db.get(RunRecord, run_id)
        assert run.started_by == viewer_id and run.trigger_kind == "app" and run.input["patient_name"] == "Asha"
        run.status, run.output = "success", {"message": "Booked"}
        db.commit()
    assert fake.started
    read = client.get(f"/apps/{app_id}/blocks/form/runs/{run_id}", headers=_headers(viewer)).json()
    assert read["status"] == "success" and read["output"] == {"message": "Booked"}


def test_private_agent_is_refused_in_an_app(client, monkeypatch):
    _fake_temporal(monkeypatch)
    ws, owner, people, app_id, agent_id = _published_form_app(client, "s2-private", "viewer")
    viewer, _ = people["viewer"]
    client.put(f"/graphs/{agent_id}/sharing", json={"visibility": "private"}, headers=_headers(owner))
    assert client.get(f"/apps/{app_id}/blocks/form/agent", headers=_headers(viewer)).status_code == 403
    assert _start(client, viewer, app_id, input={}).status_code == 403
    matrix = client.get(f"/workspaces/{ws}/permissions", headers=_headers(owner)).json()["matrix"]
    client.put(f"/graphs/{agent_id}/sharing", json={"visibility": "workspace"}, headers=_headers(owner))
    matrix["viewer"] = [k for k in matrix["viewer"] if k != "apps.agents.run"]
    client.put(f"/workspaces/{ws}/permissions", json={"matrix": matrix}, headers=_headers(owner))
    assert _start(client, viewer, app_id, input={}).status_code == 403


def test_runs_are_readable_only_by_who_started_them(client, monkeypatch):
    _fake_temporal(monkeypatch)
    ws, owner, people, app_id, agent_id = _published_form_app(client, "s2-own", "viewer")
    viewer, _ = people["viewer"]
    run_id = _start(client, owner, app_id, input={"patient_name": "X"}).json()["run_id"]
    assert client.get(f"/apps/{app_id}/blocks/form/runs/{run_id}", headers=_headers(viewer)).status_code == 404
    other = client.post(f"/graphs/{agent_id}/runs", json={"input": {}}, headers=_headers(owner)).json()["id"]
    assert client.get(f"/apps/{app_id}/blocks/form/runs/{other}", headers=_headers(owner)).status_code == 404


def test_unpublished_or_paused_agent_is_explained(client, monkeypatch):
    _fake_temporal(monkeypatch)
    ws, owner, _, app_id, agent_id = _published_form_app(client, "s2-state")
    assert client.post(f"/graphs/{agent_id}/pause", headers=_headers(owner)).status_code == 200
    assert _start(client, owner, app_id, input={}).status_code == 423
    client.post(f"/graphs/{agent_id}/resume", headers=_headers(owner))
    assert client.post(f"/graphs/{agent_id}/unpublish", headers=_headers(owner)).status_code == 200
    r = _start(client, owner, app_id, input={})
    assert r.status_code == 409 and "publish" in r.json()["detail"].lower()
    info = client.get(f"/apps/{app_id}/blocks/form/agent", headers=_headers(owner)).json()
    assert info["agent"]["published_version"] is None


def test_chat_block_sends_message_and_session(client, monkeypatch):
    _fake_temporal(monkeypatch)
    ws, owner, _, app_id, _ = _published_form_app(client, "s2-chat", chat=True)
    assert client.get(f"/apps/{app_id}/blocks/form/agent", headers=_headers(owner)).json()["chat"] is True
    r = _start(client, owner, app_id, message="Is Dr Rao in today?", session_id="sess-1")
    assert r.status_code == 202, r.text
    with SessionLocal() as db:
        run_input = db.get(RunRecord, r.json()["run_id"]).input
    assert run_input["message"] == "Is Dr Rao in today?" and run_input["session_id"].endswith(":sess-1")


def test_row_action_runs_with_masked_values(client, monkeypatch, clinic_url):
    _fake_temporal(monkeypatch)
    ws, owner, people, app_id, definition = _clinic_app(client, "s2-row", clinic_url, "viewer")
    agent_id = _agent(client, owner, ws)
    client.post(f"/graphs/{agent_id}/publish", json={}, headers=_headers(owner))
    definition["pages"][0]["rows"][0]["blocks"][0]["config"]["row_action_agent_id"] = agent_id
    assert _save(client, owner, app_id, definition).status_code == 200
    assert client.post(f"/apps/{app_id}/publish", headers=_headers(owner)).status_code == 200
    viewer, _ = people["viewer"]
    row = _data(client, viewer, app_id, "tbl").json()["rows"][0]
    r = _start(client, viewer, app_id, block="tbl", input=row)
    assert r.status_code == 202, r.text
    with SessionLocal() as db:
        assert db.get(RunRecord, r.json()["run_id"]).input["phone"] != "555-0101"


def test_agent_runs_are_audited_without_inputs(client, monkeypatch):
    _fake_temporal(monkeypatch)
    ws, owner, _, app_id, agent_id = _published_form_app(client, "s2-audit")
    run_id = _start(client, owner, app_id, input={"patient_name": "Secret Name"}).json()["run_id"]
    with SessionLocal() as db:
        event = db.query(AuditEventRecord).filter_by(workspace_id=ws, action="app.agent_run").one()
    assert event.details["run_id"] == run_id and event.details["agent_id"] == agent_id
    assert "Secret Name" not in str(event.details)


# ----------------------------------------------------------------- slice 2 review fixes
def test_chat_sessions_are_scoped_to_the_person(client, monkeypatch):
    _fake_temporal(monkeypatch)
    ws, owner, people, app_id, _ = _published_form_app(client, "s2fix-sess", "viewer", chat=True)
    viewer, _ = people["viewer"]
    a = _start(client, owner, app_id, message="hi", session_id="same").json()["run_id"]
    b = _start(client, viewer, app_id, message="hi", session_id="same").json()["run_id"]
    with SessionLocal() as db:
        sa, sb = db.get(RunRecord, a).input["session_id"], db.get(RunRecord, b).input["session_id"]
    assert sa != sb and sa.startswith(f"app:{app_id}:form:")


def test_form_input_cannot_set_a_session(client, monkeypatch):
    _fake_temporal(monkeypatch)
    ws, owner, _, app_id, _ = _published_form_app(client, "s2fix-forminput")
    run_id = _start(client, owner, app_id, input={"patient_name": "A", "session_id": "someone-else"}).json()["run_id"]
    with SessionLocal() as db:
        assert "session_id" not in db.get(RunRecord, run_id).input


def test_builder_needs_edit_access_to_the_agents_they_place(client):
    ws, owner, people = _team(client, "s2fix-place", "editor")
    editor, editor_id = people["editor"]
    private_agent = _agent(client, owner, ws, "Private one")
    client.put(f"/graphs/{private_agent}/sharing", json={"visibility": "shared",
               "shares": [{"user_id": editor_id, "access": "view"}]}, headers=_headers(owner))
    app_id = _new_app(client, editor, ws, slug="editor-app")["id"]
    r_private = _save(client, editor, app_id, _form_page(private_agent))
    r_missing = _save(client, editor, app_id, _form_page(999999))
    assert r_private.status_code == 422 and r_missing.status_code == 422
    assert r_private.json()["detail"] == r_missing.json()["detail"]  # does not reveal that the private agent exists
    assert "Private one" not in r_private.json()["detail"]


def test_form_input_must_be_small_and_flat(client, monkeypatch):
    _fake_temporal(monkeypatch)
    ws, owner, _, app_id, _ = _published_form_app(client, "s2fix-size")
    assert _start(client, owner, app_id, input={"patient_name": {"nested": 1}}).status_code == 422
    assert _start(client, owner, app_id, input={"patient_name": "x" * 5000}).status_code == 422
    assert _start(client, owner, app_id, input={"patient_name": "Asha", "age": 41, "urgent": True}).status_code == 202


def test_app_runs_are_limited_per_person(client, monkeypatch):
    _fake_temporal(monkeypatch)
    ws, owner, _, app_id, _ = _published_form_app(client, "s2fix-rate")
    replies = [_start(client, owner, app_id, input={"patient_name": str(i)}) for i in range(11)]
    assert [r.status_code for r in replies[:10]] == [202] * 10
    assert replies[10].status_code == 429 and "Too many" in replies[10].json()["detail"]
