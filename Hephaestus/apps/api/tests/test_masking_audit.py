"""Masking + field-access audit - on a clinic database and on a bank customer database (same code, any industry)."""

import sqlite3
import tempfile
from pathlib import Path

import pytest

from app.config import get_settings
from app.db import SessionLocal
from app.models import AuditEventRecord, GraphRecord, RunRecord
from tests.test_api import _headers, _signup

INTERNAL = {"X-Internal-Token": "test-internal-token"}
DICTIONARY = {
    "today": "2026-11-13", "sensitive_data": True,
    "masking": {"name": "initials", "date_of_birth": "age", "phone": "last4", "ssn": "hide"},
    "concepts": {"patient": {"table": "patients", "columns": {"id": "mrn", "name": "name"}}},
}


@pytest.fixture()
def clinic_db(monkeypatch):
    monkeypatch.setattr(get_settings(), "data_sources_allow_sqlite", True)
    path = Path(tempfile.mkdtemp()) / "clinic.db"
    with sqlite3.connect(path) as conn:
        conn.execute("create table patients (mrn text, name text, date_of_birth text, phone text, ssn text)")
        conn.executemany("insert into patients values (?, ?, ?, ?, ?)", [
            ("P-1", "Jane Ann Doe", "1980-11-14", "3125550199", "123-45-6789"),
            ("P-2", "Omar Haddad", "1999-01-02", "7735550142", "987-65-4321")])
    return f"sqlite:///{path.as_posix()}"


def _clinic(client, email, url, **dictionary_extra):
    owner = _signup(client, email)
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    source = client.post(f"/workspaces/{ws}/data-sources", headers=_headers(owner),
                         json={"name": "Clinic EHR", "url": url, "description": "patients"}).json()
    saved = client.patch(f"/data-sources/{source['id']}", headers=_headers(owner),
                         json={"dictionary": {**DICTIONARY, **dictionary_extra}})
    assert saved.status_code == 200, saved.text
    return owner, ws, source["id"]


def _events(ws, action):
    with SessionLocal() as db:
        return db.query(AuditEventRecord).filter_by(workspace_id=ws, action=action).all()


def test_workflows_get_masked_values_and_every_read_is_logged(client, clinic_db):
    _, ws, source = _clinic(client, "dr@mask-clinic.test", clinic_db)
    with SessionLocal() as db:
        graph = GraphRecord(name="Lab tracking", workspace_id=ws, definition={"nodes": [   # queries a person saved
            {"id": "a", "type": "database", "config": {"sql": "SELECT * FROM patients ORDER BY mrn"}},
            {"id": "b", "type": "database", "config": {"sql": "SELECT name AS mrn FROM patients"}},
            {"id": "c", "type": "database", "config": {"sql": "SELECT mrn, name FROM patients ORDER BY mrn"}}],
            "edges": []})
        db.add(graph)
        db.flush()
        db.add(RunRecord(graph_id=graph.id, workflow_id="wf-mask-1", status="running", input={}))
        db.commit()
    result = client.post(f"/internal/data-sources/{source}/run?workflow_id=wf-mask-1", headers=INTERNAL,
                         json={"sql": "SELECT * FROM patients ORDER BY mrn"}).json()
    assert result["rows"][0] == {"mrn": "P-1", "name": "J.A.D.", "date_of_birth": 45, "phone": "••••0199",
                                 "ssn": "[hidden]"}
    assert result["masked_columns"] == ["date_of_birth", "name", "phone", "ssn"]
    [event] = _events(ws, "data_source.workflow_query")
    assert event.details["record_ids"] == ["P-1", "P-2"] and event.details["by"] == "workflow"
    assert "Jane" not in str(event.details) and "3125550199" not in str(event.details)  # ids only, never values

    sneaky = client.post(f"/internal/data-sources/{source}/run?workflow_id=wf-mask-1", headers=INTERNAL,
                         json={"sql": "SELECT name AS mrn FROM patients"})
    assert sneaky.status_code == 422 and "masked column" in sneaky.json()["detail"]


def test_agents_are_told_which_columns_are_masked(client, clinic_db):
    _, ws, source = _clinic(client, "nurse@mask-clinic.test", clinic_db)
    with SessionLocal() as db:
        graph = GraphRecord(name="Briefing", definition={"nodes": [], "edges": []}, workspace_id=ws)
        db.add(graph)
        db.flush()
        db.add(RunRecord(graph_id=graph.id, workflow_id="wf-mask-2", status="running", input={}))
        db.commit()
    seen = client.post(f"/internal/data-sources/{source}/run?workflow_id=wf-mask-2", headers=INTERNAL,
                       json={"action": "list_tables"}).json()
    assert seen["masked_columns"]["name"] == "initials"


def test_people_see_masked_values_unless_their_role_is_allowed(client, clinic_db):
    owner, ws, source = _clinic(client, "owner@mask-clinic.test", clinic_db)
    masked = client.post(f"/data-sources/{source}/query", headers=_headers(owner),
                         json={"sql": "SELECT mrn, name FROM patients ORDER BY mrn"}).json()
    assert masked["rows"][0]["name"] == "J.A.D."
    client.patch(f"/data-sources/{source}", headers=_headers(owner),
                 json={"dictionary": {**DICTIONARY, "unmasked_roles": ["owner"]}})
    real = client.post(f"/data-sources/{source}/query", headers=_headers(owner),
                       json={"sql": "SELECT mrn, name FROM patients ORDER BY mrn"}).json()
    assert real["rows"][0]["name"] == "Jane Ann Doe"
    events = _events(ws, "data_source.query")
    assert [e.details["unmasked"] for e in events] == [False, True]  # the log shows who saw real values
    assert events[-1].details["role"] == "owner"


def test_wrong_masking_settings_are_explained(client, clinic_db):
    owner, _, source = _clinic(client, "it@mask-clinic.test", clinic_db)
    for bad, reason in (({"masking": {"name": "scramble"}}, "must be one of"),
                        ({"unmasked_roles": ["viewer"]}, "unmasked_roles")):
        response = client.patch(f"/data-sources/{source}", headers=_headers(owner), json={"dictionary": {**DICTIONARY, **bad}})
        assert response.status_code == 422 and reason in response.json()["detail"]
    typo = client.patch(f"/data-sources/{source}", headers=_headers(owner),
                        json={"dictionary": {**DICTIONARY, "masking": {"phnoe": "last4"}}}).json()
    assert any("phnoe" in w for w in typo["dictionary_warnings"])


@pytest.fixture()
def bank_db(monkeypatch):
    monkeypatch.setattr(get_settings(), "data_sources_allow_sqlite", True)
    path = Path(tempfile.mkdtemp()) / "bank.db"
    with sqlite3.connect(path) as conn:
        conn.execute("create table accounts (cust_ref text, holder text, pan text, account_no text, balance numeric)")
        conn.execute("insert into accounts values ('C-9', 'Ravi Kumar Shah', 'ABCDE1234F', '001234567890', 5000)")
    return f"sqlite:///{path.as_posix()}"


def test_same_masking_and_audit_on_a_bank_database(client, bank_db):
    owner = _signup(client, "ops@mask-bank.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    source = client.post(f"/workspaces/{ws}/data-sources", headers=_headers(owner),
                         json={"name": "Core banking", "url": bank_db, "description": "accounts"}).json()["id"]
    saved = client.patch(f"/data-sources/{source}", headers=_headers(owner), json={"dictionary": {
        "sensitive_data": True, "audit_id_columns": ["cust_ref"],
        "masking": {"holder": "initials", "pan": "hide", "account_no": "last4"}}})
    assert saved.status_code == 200, saved.text
    row = client.post(f"/data-sources/{source}/query", headers=_headers(owner),
                      json={"sql": "SELECT * FROM accounts"}).json()["rows"][0]
    assert row == {"cust_ref": "C-9", "holder": "R.K.S.", "pan": "[hidden]", "account_no": "••••7890", "balance": 5000}
    [event] = _events(ws, "data_source.query")
    assert event.details["record_ids"] == ["C-9"] and "Ravi" not in str(event.details)
