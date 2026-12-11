"""Steps 3a + 3c: discover a database's structure (code only) and propose an Ontology for review."""
import sqlite3
import tempfile
from pathlib import Path

import pytest

from app.config import get_settings

from .test_api import _headers, _signup


@pytest.fixture
def crm_db(monkeypatch):
    monkeypatch.setattr(get_settings(), "data_sources_allow_sqlite", True)
    path = Path(tempfile.mkdtemp()) / "crm.db"
    with sqlite3.connect(path) as conn:
        conn.execute("create table clients (id integer primary key, full_name text, email text, phone text, city text)")
        conn.execute("create table cases (case_id integer primary key, client_id integer references clients(id), "
                     "title text, opened_on date, fee numeric)")
        conn.execute("create table notes (note_id integer, case_id integer, body text)")      # no constraints
        conn.execute("create view open_cases as select case_id, title from cases")
        conn.executemany("insert into clients (full_name, email, phone, city) values (?, ?, ?, ?)",
                         [("Asha Rao", "asha@x.test", "+91 98450 11111", "Pune"), ("Ravi Shah", "ravi@x.test", "+91 98450 22222", "Goa")])
        conn.executemany("insert into cases (client_id, title, opened_on, fee) values (?, ?, ?, ?)",
                         [(1, "Lease dispute", "2026-10-01", 5000), (2, "Will", "2026-11-02", 1500)])
        conn.executemany("insert into notes values (?, ?, ?)", [(1, 1, "called"), (2, 1, "emailed"), (3, 2, "signed")])
    return path


def _setup(client, prefix, path):
    owner = _signup(client, f"{prefix}@discover.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    source = client.post(f"/workspaces/{ws}/data-sources", headers=_headers(owner),
                         json={"name": "Law firm", "url": f"sqlite:///{path.as_posix()}"})
    assert source.status_code == 201, source.text
    return owner, ws, source.json()["id"]


def test_discovery_finds_keys_links_counts_and_sensitive_columns(client, crm_db):
    owner, ws, source = _setup(client, "disc", crm_db)
    r = client.post(f"/data-sources/{source}/discover", headers=_headers(owner))
    assert r.status_code == 200, r.text
    tables = {t["name"]: t for t in r.json()["tables"]}
    assert set(tables) == {"clients", "cases", "notes", "open_cases"}
    assert (tables["clients"]["key"], tables["clients"]["key_evidence"]) == ("id", "primary key")
    assert (tables["notes"]["key"], tables["notes"]["key_evidence"]) == ("note_id", "unique in sample")
    assert tables["open_cases"]["kind"] == "view" and tables["open_cases"]["key"] == "case_id"
    assert tables["clients"]["rows"] == 2 and tables["notes"]["rows"] == 3
    assert tables["clients"]["sensitive"] == {"full_name": "initials", "email": "hide", "phone": "last4"}
    links = {(l["from_table"], l["column"], l["to_table"], l["evidence"]) for l in r.json()["links"]}
    assert ("cases", "client_id", "clients", "foreign key") in links
    assert not any(l[0] == "notes" and l[1] == "case_id" for l in links)     # case_id is also open_cases. key
    assert any("case_id" in w for w in r.json()["warnings"])                  # ambiguous -> warned, not guessed


def test_proposal_is_built_from_real_names_and_saves_nothing(client, crm_db):
    owner, ws, source = _setup(client, "prop", crm_db)
    before = client.get(f"/workspaces/{ws}/ontology", headers=_headers(owner)).json()
    r = client.post(f"/workspaces/{ws}/ontology/proposal", headers=_headers(owner), json={"data_source_id": source})
    assert r.status_code == 200, r.text
    types = r.json()["proposal"]["types"]
    assert {"clients", "cases", "notes"} <= set(types)
    assert types["clients"]["key"] == "id" and types["clients"]["properties"]["email"]["mask"] == "hide"
    assert types["cases"]["mappings"][0]["table"] == "cases"
    assert {"name": "cases_client_id", "from": "cases", "to": "clients", "via": "client_id",
            "label": "Client id (foreign key)"} in r.json()["proposal"]["links"]
    after = client.get(f"/workspaces/{ws}/ontology", headers=_headers(owner)).json()
    assert after["draft"] == before["draft"]                                   # nothing saved until a person adds it
    saved = client.put(f"/workspaces/{ws}/ontology", headers=_headers(owner), json={      # the review screen's "add"
        "draft": {"types": {**before["draft"]["types"], "clients": types["clients"], "cases": types["cases"]},
                  "links": before["draft"]["links"] + [l for l in r.json()["proposal"]["links"] if l["from"] == "cases"]},
        "base_updated_at": before["updated_at"]})
    assert saved.status_code == 200, saved.text


def test_other_workspaces_cannot_discover_or_propose(client, crm_db):
    owner, ws, source = _setup(client, "iso", crm_db)
    rival = _signup(client, "iso-rival@discover.test")
    rival_ws = client.get("/workspaces", headers=_headers(rival)).json()[0]["id"]
    assert client.post(f"/data-sources/{source}/discover", headers=_headers(rival)).status_code in (403, 404)
    assert client.post(f"/workspaces/{rival_ws}/ontology/proposal", headers=_headers(rival),
                       json={"data_source_id": source}).status_code == 404
    assert client.post(f"/workspaces/{ws}/ontology/proposal", headers=_headers(rival),
                       json={"data_source_id": source}).status_code in (403, 404)


# ---- step 3b: AI-improved proposal (the AI call is faked; the rules are real)

import json as _json

import httpx

from app.db import SessionLocal
from app.models import AuditEventRecord, CredentialRecord
from app.services.credentials import encrypt_value


def _key(ws, agreement=False):
    data = {"api_key": "k", "base_url": "https://api.groq.com/openai/v1", **({"data_agreement": True} if agreement else {})}
    with SessionLocal() as db:
        cred = CredentialRecord(workspace_id=ws, name="AI", type="api_key", encrypted_data=encrypt_value(_json.dumps(data)))
        db.add(cred)
        db.commit()
        return cred.id


@pytest.fixture
def fake_ai(monkeypatch):
    calls = []
    reply = {"tables": [{"table": "clients", "type_name": "client", "label": "Client", "concept": "customer",
                         "columns": {"city": {"label": "City", "mask": "hide"}, "made_up": {"label": "x"}}},
                        {"table": "cases", "type_name": "legal_case", "label": "Legal case"}]}

    def post(url, json=None, headers=None, timeout=None):
        calls.append({"url": url, "body": json})
        return httpx.Response(200, json={"choices": [{"message": {"content": _json.dumps(reply)}}],
                                         "usage": {"prompt_tokens": 900, "completion_tokens": 120}},
                              request=httpx.Request("POST", url))
    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr("app.services.ontology._llm_endpoint", lambda base: base + "/chat/completions")
    return calls


def test_ai_improves_names_but_only_real_tables_and_columns(client, crm_db, fake_ai):
    owner, ws, source = _setup(client, "ai-ok", crm_db)
    key = _key(ws)
    r = client.post(f"/workspaces/{ws}/ontology/proposal", headers=_headers(owner),
                    json={"data_source_id": source, "ai": {"credential_id": key, "model": "openai/gpt-oss-120b"}})
    assert r.status_code == 200, r.text
    body = r.json()
    types = body["proposal"]["types"]
    assert "client" in types and "legal_case" in types and "clients" not in types
    assert types["client"]["label"] == "Client" and types["client"]["properties"]["city"]["mask"] == "hide"
    assert types["client"]["mappings"][0]["table"] == "clients"                 # still the real table
    assert {"from": "legal_case", "to": "client", "via": "client_id"}.items() <= next(
        l for l in body["proposal"]["links"] if l["from"] == "legal_case").items()
    assert any("made_up" in i for i in body["ai"]["ignored"]) and body["ai"]["tokens"] == {"input": 900, "output": 120}
    sent = _json.dumps(fake_ai[0]["body"])
    assert "Asha" not in sent and "asha@x.test" not in sent                     # names only, never row values
    with SessionLocal() as db:
        event = db.query(AuditEventRecord).filter_by(action="ontology.propose").order_by(AuditEventRecord.id.desc()).first()
        assert event.details["ai"]["applied"] >= 3 and event.details["ai"]["credential_id"] == key


def test_sensitive_databases_need_a_key_with_a_data_agreement(client, crm_db, fake_ai):
    owner, ws, source = _setup(client, "ai-sens", crm_db)
    patched = client.patch(f"/data-sources/{source}", headers=_headers(owner),
                           json={"dictionary": {"masking": {"email": "hide"}}})       # masked columns = sensitive
    assert patched.status_code == 200, patched.text
    ask = lambda key: client.post(f"/workspaces/{ws}/ontology/proposal", headers=_headers(owner),
                                  json={"data_source_id": source, "ai": {"credential_id": key, "model": "m"}})
    refused = ask(_key(ws))
    assert refused.status_code == 422 and "data-protection agreement" in refused.text and fake_ai == []
    assert ask(_key(ws, agreement=True)).status_code == 200


def test_keys_of_other_workspaces_and_ai_outages(client, crm_db, monkeypatch):
    owner, ws, source = _setup(client, "ai-iso", crm_db)
    rival = _signup(client, "ai-iso-rival@discover.test")
    rival_key = _key(client.get("/workspaces", headers=_headers(rival)).json()[0]["id"])
    r = client.post(f"/workspaces/{ws}/ontology/proposal", headers=_headers(owner),
                    json={"data_source_id": source, "ai": {"credential_id": rival_key, "model": "m"}})
    assert r.status_code == 404
    monkeypatch.setattr("app.services.ontology._llm_endpoint", lambda base: base + "/chat/completions")

    def down(*args, **kwargs):
        raise httpx.ConnectError("no route")
    monkeypatch.setattr(httpx, "post", down)
    r = client.post(f"/workspaces/{ws}/ontology/proposal", headers=_headers(owner),
                    json={"data_source_id": source, "ai": {"credential_id": _key(ws), "model": "m"}})
    assert r.status_code == 502 and "without AI" in r.text


def test_ai_proposals_are_limited_per_workspace_per_hour(client, crm_db, fake_ai):
    from app.routes.ontology import AI_PROPOSALS_PER_HOUR

    owner, ws, source = _setup(client, "ai-rate", crm_db)
    key = _key(ws)
    codes = [client.post(f"/workspaces/{ws}/ontology/proposal", headers=_headers(owner),
                         json={"data_source_id": source, "ai": {"credential_id": key, "model": "m"}}).status_code
             for _ in range(AI_PROPOSALS_PER_HOUR + 1)]
    assert codes[:AI_PROPOSALS_PER_HOUR] == [200] * AI_PROPOSALS_PER_HOUR and codes[-1] == 429
    assert len(fake_ai) == AI_PROPOSALS_PER_HOUR                                  # the 6th never reached the AI
    without_ai = client.post(f"/workspaces/{ws}/ontology/proposal", headers=_headers(owner), json={"data_source_id": source})
    assert without_ai.status_code == 200                                          # code-only discovery still works
