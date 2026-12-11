"""#10 Update records: writable list, preview, approval, unchanged-since-preview, one transaction, history, retries."""

import sqlite3
import tempfile
from pathlib import Path

import pytest

from app.config import get_settings
from app.db import SessionLocal
from app.models import AuditEventRecord, GraphRecord, RecordChangeRecord, RunRecord, UserRecord
from app.services.audit import audit
from tests.test_api import _headers, _signup

INTERNAL = {"X-Internal-Token": "test-internal-token"}
WRITABLE = {"orders": {"key": "id", "update": ["status", "note"], "insert": ["customer", "status", "note"]},
            "sync_log": {"key": "id", "insert": ["message"], "approval": False}}


@pytest.fixture()
def shop_db(monkeypatch):
    monkeypatch.setattr(get_settings(), "data_sources_allow_sqlite", True)
    path = Path(tempfile.mkdtemp()) / "shop.db"
    with sqlite3.connect(path) as conn:
        conn.execute("create table orders (id integer primary key, customer text, status text, note text, total numeric)")
        conn.executemany("insert into orders (customer, status, note, total) values (?, ?, ?, ?)",
                         [("Asha Rao", "open", "", 120), ("Ravi Shah", "open", "", 80), ("Mei Lin", "paid", "", 50)])
        conn.execute("create table sync_log (id integer primary key, message text)")
    return path


def _db(path, sql, *args):
    with sqlite3.connect(path) as conn:
        return conn.execute(sql, args).fetchall()


def _setup(client, email, path, writable=WRITABLE, masking=None):
    owner = _signup(client, email)
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    url = f"sqlite:///{path.as_posix()}"
    source = client.post(f"/workspaces/{ws}/data-sources", headers=_headers(owner),
                         json={"name": "Shop", "url": url, "description": "orders"}).json()["id"]
    dictionary = {"writable": writable, **({"masking": masking} if masking else {})}
    saved = client.patch(f"/data-sources/{source}", headers=_headers(owner), json={"write_url": url, "dictionary": dictionary})
    assert saved.status_code == 200, saved.text
    assert saved.json()["writes_enabled"] is True and url not in saved.text
    with SessionLocal() as db:
        graph = GraphRecord(name="Mark paid", workspace_id=ws, definition={  # a fixed 'Update records' step
            "nodes": [{"id": "upd", "type": "update_records", "label": "Mark paid", "config": {}}], "edges": []})
        db.add(graph)
        db.flush()
        run = RunRecord(graph_id=graph.id, workflow_id=f"wf-{email}", status="running", input={})
        db.add(run)
        db.commit()
        run_id = run.id
    return owner, ws, source, f"wf-{email}", run_id


def _write(client, source, workflow_id, **body):
    return client.post(f"/internal/data-sources/{source}/write?workflow_id={workflow_id}", headers=INTERNAL,
                       json={"block_id": "upd", **body})


def _approve(email, ws, run_id):
    with SessionLocal() as db:
        user = db.query(UserRecord).filter_by(email=email).one()
        audit(None, db, "run.approve", user=user, resource_type="run", resource_id=run_id, workspace_id=ws)


def test_preview_approve_apply_and_history(client, shop_db):
    owner, ws, source, wf, run_id = _setup(client, "ops@writes.test", shop_db, masking={"note": "hide"})
    rows = [{"id": 1, "status": "paid", "note": "bank ref 77"}, {"id": 2, "status": "open"}]  # 2 is already open
    preview = _write(client, source, wf, action="preview", operation="update", table="orders", rows=rows).json()
    assert preview["changes"] == [{"operation": "update", "record_key": "1", "key_value": 1,
                                   "before": {"note": "", "status": "open"}, "after": {"note": "bank ref 77", "status": "paid"},
                                   "changed": ["note", "status"]}]
    assert preview["unchanged"] == 1 and preview["problems"] == [] and _db(shop_db, "select status from orders where id=1") == [("open",)]

    refused = _write(client, source, wf, action="apply", operation="update", table="orders", rows=rows)
    assert refused.status_code == 422 and "approval" in refused.json()["detail"]
    assert _db(shop_db, "select status from orders where id=1") == [("open",)]  # nothing changed

    _approve("ops@writes.test", ws, run_id)
    done = _write(client, source, wf, action="apply", operation="update", table="orders", rows=rows, expected=preview)
    assert done.status_code == 200, done.text
    assert done.json()["applied"] == 1 and done.json()["approved_by"] is not None
    assert _db(shop_db, "select status, note from orders where id=1") == [("paid", "bank ref 77")]

    again = _write(client, source, wf, action="apply", operation="update", table="orders", rows=rows).json()
    assert again["applied"] == 0  # retried step: no second write (and nothing left to change anyway)

    history = client.get(f"/data-sources/{source}/changes", headers=_headers(owner)).json()
    assert history[0]["status"] == "applied" and history[0]["before"] == {"note": "", "status": "open"}  # empty stays empty
    assert history[0]["after"] == {"note": "[hidden]", "status": "paid"}  # masked columns stay masked
    with SessionLocal() as db:
        assert db.query(AuditEventRecord).filter_by(workspace_id=ws, action="data_source.write", outcome="success").count() == 1


def test_records_changed_since_the_preview_are_not_overwritten(client, shop_db):
    _, ws, source, wf, run_id = _setup(client, "lead@writes.test", shop_db)
    rows = [{"id": 2, "status": "cancelled"}]
    preview = _write(client, source, wf, action="preview", operation="update", table="orders", rows=rows).json()
    _db(shop_db, "update orders set status = 'paid' where id = 2")  # someone paid meanwhile
    _approve("lead@writes.test", ws, run_id)
    stale = _write(client, source, wf, action="apply", operation="update", table="orders", rows=rows, expected=preview)
    assert stale.status_code == 409 and "different from the approved preview" in stale.json()["detail"]
    assert _db(shop_db, "select status from orders where id=2") == [("paid",)]


def test_only_listed_tables_and_columns_and_never_delete(client, shop_db):
    _, ws, source, wf, run_id = _setup(client, "it@writes.test", shop_db)
    bad = _write(client, source, wf, action="preview", operation="update", table="orders",
                 rows=[{"id": 1, "total": 0}, {"id": 99, "status": "paid"}]).json()
    assert any("'total' can't be changed" in p for p in bad["problems"])
    assert any("no record with id = 99" in p for p in bad["problems"])
    for body, reason in (({"table": "customers"}, "not writable"), ({"operation": "delete"}, "never deleted")):
        response = _write(client, source, wf, **{"action": "preview", "operation": "update", "table": "orders",
                                                 "rows": [{"id": 1}], **body})
        assert response.status_code == 422 and reason in response.json()["detail"]
    _approve("it@writes.test", ws, run_id)
    with_problems = _write(client, source, wf, action="apply", operation="update", table="orders",
                           rows=[{"id": 1, "status": "paid"}, {"id": 99, "status": "paid"}])
    assert with_problems.status_code == 422 and _db(shop_db, "select status from orders where id=1") == [("open",)]


def test_inserts_are_never_doubled_on_retry_and_approval_can_be_waived_per_table(client, shop_db):
    _, ws, source, wf, _ = _setup(client, "sync@writes.test", shop_db)
    first = _write(client, source, wf, action="apply", operation="insert", table="sync_log",
                   rows=[{"message": "nightly sync ok"}])
    assert first.status_code == 200, first.text  # approval: false on this table
    retry = _write(client, source, wf, action="apply", operation="insert", table="sync_log",
                   rows=[{"message": "nightly sync ok"}]).json()
    assert retry["already_applied"] == 1 and _db(shop_db, "select count(*) from sync_log") == [(1,)]
    needs_ok = _write(client, source, wf, action="apply", operation="insert", table="orders",
                      rows=[{"customer": "New", "status": "open"}])
    assert needs_ok.status_code == 422 and "approval" in needs_ok.json()["detail"]


def test_write_settings_are_checked(client, shop_db):
    owner, _, source, _, _ = _setup(client, "owner@writes.test", shop_db)
    other = Path(tempfile.mkdtemp()) / "other.db"
    sqlite3.connect(other).close()
    response = client.patch(f"/data-sources/{source}", headers=_headers(owner),
                            json={"write_url": f"sqlite:///{other.as_posix()}"})
    assert response.status_code == 422 and "same database" in response.json()["detail"]
    for writable, reason in (({"nope": {"key": "id", "update": ["x"]}}, "no table"),
                             ({"orders": {"key": "id", "update": ["id"]}}, "key column"),
                             ({"orders": {"key": "id", "update": ["colour"]}}, "does not exist")):
        bad = client.patch(f"/data-sources/{source}", headers=_headers(owner), json={"dictionary": {"writable": writable}})
        assert bad.status_code == 422 and reason in bad.json()["detail"]


# ---- AI agents only read: writes come only from a fixed 'Update records' step (agentforge_core/agent_rules.py)

@pytest.mark.parametrize("block_id", ["tool:fix_record", "tool:upd", "not-a-step", ""])
def test_writes_from_agent_tools_or_unknown_steps_are_refused(client, shop_db, block_id):
    _, _, source, workflow_id, _ = _setup(client, f"agent{abs(hash(block_id))}@writes.test", shop_db)
    response = client.post(f"/internal/data-sources/{source}/write?workflow_id={workflow_id}", headers=INTERNAL,
                           json={"block_id": block_id, "action": "apply", "operation": "update", "table": "orders",
                                 "rows": [{"id": 1, "status": "paid"}]})
    assert response.status_code == 403 and "only read" in response.text


def test_a_workflow_that_gives_an_agent_a_write_tool_cannot_start():
    from agentforge_core.agent_rules import agent_write_tools

    writer = {"name": "fix_record", "node": {"type": "update_records", "config": {}}}
    reader = {"name": "query", "node": {"type": "database", "config": {"action": "query"}}}
    sub = {"name": "helper", "node": {"type": "agent", "config": {"tools": [writer]}}}
    ir = lambda tools: {"nodes": {"a": {"id": "a", "type": "agent", "label": "Clerk", "config": {"tools": tools}}}}
    assert agent_write_tools(ir([reader])) == []
    assert agent_write_tools(ir([reader, writer])) == ["Clerk > fix_record"]
    assert agent_write_tools(ir([sub])) == ["Clerk > helper > fix_record"]          # sub-agents count too
    fixed_step = {"nodes": {"u": {"id": "u", "type": "update_records", "label": "Mark paid", "config": {}}}}
    assert agent_write_tools(fixed_step) == []                                      # a fixed step is allowed
