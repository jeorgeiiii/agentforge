"""Ontology (slice 3a): one per workspace, draft then publish, and it owns the data dictionary's concepts."""
from app.db import SessionLocal
from app.services import ontology, permissions
from tests.test_api import _headers
from tests.test_data_sources import _owner_with_source, company_db  # noqa: F401


def test_ontology_permission_keys():
    assert permissions.role_has(None, "viewer", "build.ontology.view")
    assert not permissions.role_has(None, "editor", "build.ontology.edit")
    assert permissions.role_has(None, "owner", "build.ontology.edit")


def test_upgrade_copies_dictionary_concepts(client, company_db):  # noqa: F811
    owner, ws, source = _owner_with_source(client, "owner@onto-upgrade.test", company_db)
    r = client.patch(f"/data-sources/{source['id']}", headers=_headers(owner), json={"dictionary": {
        "concepts": {"customer": {"table": "customers", "columns": {"id": "id", "name": "name"}, "notes": "All of them"}}}})
    assert r.status_code == 200, r.text
    with SessionLocal() as db:
        record = ontology.ensure_for_workspace(db, ws)
        assert record.published_version == 1
        published = ontology.published_definition(db, record)
    customer = published["types"]["customer"]
    assert customer["mappings"] == [{"data_source_id": source["id"], "table": "customers",
                                     "columns": {"id": "id", "name": "name"}, "notes": "All of them"}]
    assert "patient" in published["types"]  # the standard concepts are all there
    with SessionLocal() as db:
        assert ontology.ensure_for_workspace(db, ws).id == record.id  # once only


# ----------------------------------------------------------------- Task 2: draft, publish, versions
from app.models import AuditEventRecord, DataSourceRecord, MembershipRecord  # noqa: E402
from tests.test_api import _signup  # noqa: E402


def _team(client, prefix, company_db):
    owner, ws, source = _owner_with_source(client, f"{prefix}-owner@onto.test", company_db)
    people = {}
    for role in ("editor", "viewer"):
        token = _signup(client, f"{prefix}-{role}@onto.test")
        uid = client.get("/auth/me", headers=_headers(token)).json()["id"]
        with SessionLocal() as db:
            db.add(MembershipRecord(workspace_id=ws, user_id=uid, role=role))
            db.commit()
        people[role] = token
    return owner, ws, source, people


def _get(client, token, ws):
    return client.get(f"/workspaces/{ws}/ontology", headers=_headers(token))


def _map_customer(draft, source_id):
    draft["types"]["customer"]["properties"]["email"] = {"type": "text", "sensitive": True, "mask": "redact"}
    draft["types"]["customer"]["mappings"] = [{"data_source_id": source_id, "table": "customers",
                                               "columns": {"id": "id", "name": "name", "email": "email"}}]
    draft["types"]["loan"]["mappings"] = [{"data_source_id": source_id, "table": "loans",
                                           "columns": {"id": "id", "principal": "amount"}}]
    draft["types"]["loan"]["properties"]["customer"] = {"type": "id"}
    draft["types"]["loan"]["mappings"][0]["columns"]["customer"] = "customer_id"
    draft["links"].append({"name": "loan_customer", "from": "loan", "to": "customer", "via": "customer"})
    return draft


def _save(client, token, ws, draft, base):
    return client.put(f"/workspaces/{ws}/ontology", json={"draft": draft, "base_updated_at": base}, headers=_headers(token))


def test_draft_then_publish_writes_the_dictionary(client, company_db):  # noqa: F811
    owner, ws, source, people = _team(client, "pub", company_db)
    current = _get(client, people["viewer"], ws)
    assert current.status_code == 200 and current.json()["published_version"] == 1
    draft = _map_customer(current.json()["draft"], source["id"])
    assert _save(client, people["editor"], ws, draft, current.json()["updated_at"]).status_code == 403
    saved = _save(client, owner, ws, draft, current.json()["updated_at"])
    assert saved.status_code == 200, saved.text
    with SessionLocal() as db:  # a draft changes nothing agents see
        assert "customer" not in ((db.get(DataSourceRecord, source["id"]).dictionary or {}).get("concepts") or {})
    published = client.post(f"/workspaces/{ws}/ontology/publish", json={"base_updated_at": saved.json()["updated_at"]},
                            headers=_headers(owner))
    assert published.status_code == 200, published.text
    assert published.json()["published_version"] == 2
    with SessionLocal() as db:
        dictionary = db.get(DataSourceRecord, source["id"]).dictionary
        assert dictionary["concepts"]["customer"] == {"table": "customers",
                                                      "columns": {"id": "id", "name": "name", "email": "email"}}
        assert dictionary["concepts"]["loan"]["columns"]["customer"] == "customer_id"
        assert dictionary["masking"]["email"] == "redact"
        assert db.query(AuditEventRecord).filter_by(workspace_id=ws, action="ontology.publish").count() == 1
    versions = client.get(f"/workspaces/{ws}/ontology/versions", headers=_headers(owner)).json()
    assert [v["version"] for v in versions] == [2, 1]


def test_a_stale_save_is_refused(client, company_db):  # noqa: F811
    owner, ws, _, _ = _team(client, "stale", company_db)
    current = _get(client, owner, ws).json()
    first = _save(client, owner, ws, current["draft"], current["updated_at"])
    assert first.status_code == 200
    second = _save(client, owner, ws, current["draft"], current["updated_at"])
    assert second.status_code == 409 and "changed" in second.json()["detail"]
    stale_publish = client.post(f"/workspaces/{ws}/ontology/publish", json={"base_updated_at": current["updated_at"]},
                                headers=_headers(owner))
    assert stale_publish.status_code == 409


def test_publish_refuses_another_workspaces_database(client, company_db):  # noqa: F811
    owner, ws, _, _ = _team(client, "foreign", company_db)
    _, _, other_source = _owner_with_source(client, "other-owner@onto.test", company_db)
    current = _get(client, owner, ws).json()
    saved = _save(client, owner, ws, _map_customer(current["draft"], other_source["id"]), current["updated_at"]).json()
    r = client.post(f"/workspaces/{ws}/ontology/publish", json={"base_updated_at": saved["updated_at"]},
                    headers=_headers(owner))
    assert r.status_code == 422 and "not a database of this workspace" in r.json()["detail"]


def test_rollback_makes_a_new_version_and_rewrites_the_dictionary(client, company_db):  # noqa: F811
    owner, ws, source, _ = _team(client, "rollback", company_db)
    current = _get(client, owner, ws).json()
    saved = _save(client, owner, ws, _map_customer(current["draft"], source["id"]), current["updated_at"]).json()
    client.post(f"/workspaces/{ws}/ontology/publish", json={"base_updated_at": saved["updated_at"]}, headers=_headers(owner))
    r = client.post(f"/workspaces/{ws}/ontology/rollback/1", headers=_headers(owner))
    assert r.status_code == 200 and r.json()["published_version"] == 3
    with SessionLocal() as db:
        dictionary = db.get(DataSourceRecord, source["id"]).dictionary
        assert "customer" not in (dictionary.get("concepts") or {}) and "email" not in (dictionary.get("masking") or {})


def test_a_dictionary_save_cannot_change_ontology_concepts(client, company_db):  # noqa: F811
    owner, ws, source, _ = _team(client, "dictsave", company_db)
    current = _get(client, owner, ws).json()
    saved = _save(client, owner, ws, _map_customer(current["draft"], source["id"]), current["updated_at"]).json()
    client.post(f"/workspaces/{ws}/ontology/publish", json={"base_updated_at": saved["updated_at"]}, headers=_headers(owner))
    r = client.patch(f"/data-sources/{source['id']}", headers=_headers(owner), json={"dictionary": {
        "notes": "Bank data", "concepts": {"customer": {"table": "loans", "columns": {}}}, "masking": {"name": "initials"}}})
    assert r.status_code == 200, r.text
    dictionary = r.json()["dictionary"]
    assert dictionary["concepts"]["customer"]["table"] == "customers"  # still the ontology's
    assert dictionary["masking"] == {"name": "initials", "email": "redact"}  # the owner's own rule kept, and the ontology's
    assert dictionary["notes"] == "Bank data"


# ----------------------------------------------------------------- Task 5: OKF export
def test_okf_export_one_page_per_type_without_connection_details(client, company_db):  # noqa: F811
    import io
    import zipfile
    owner, ws, source, people = _team(client, "okf", company_db)
    current = _get(client, owner, ws).json()
    saved = _save(client, owner, ws, _map_customer(current["draft"], source["id"]), current["updated_at"]).json()
    client.post(f"/workspaces/{ws}/ontology/publish", json={"base_updated_at": saved["updated_at"]}, headers=_headers(owner))
    r = client.get(f"/workspaces/{ws}/ontology/export.okf.zip", headers=_headers(people["viewer"]))
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    bundle = zipfile.ZipFile(io.BytesIO(r.content))
    assert "index.md" in bundle.namelist() and "objects/customer.md" in bundle.namelist()
    page = bundle.read("objects/customer.md").decode()
    assert page.startswith("---\ntype: object_type\n") and "| email | text |" in page
    assert "Customer database" in page and "customers" in page  # where it lives: database name and table
    assert "sqlite" not in page and ".db" not in page  # never the address
    loan = bundle.read("objects/loan.md").decode()
    assert "loan_customer" in loan and "customer" in loan


# ----------------------------------------------------------------- slice 3b, Task 1: actions on publish
def _store_with_referrals(client, prefix):
    from app.services import data_stores, store_import
    owner = _signup(client, f"{prefix}@onto-actions.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    uid = client.get("/auth/me", headers=_headers(owner)).json()["id"]
    with SessionLocal() as db:
        store = data_stores.provision_duckdb(db, uid, ws, name="Front desk")
        store_import.import_file(db, uid, store.id, filename="r.csv", table="refs",
                                 data=b"ref_id,mrn,status,note\n1,P-1,open,\n2,P-2,open,\n")
        sid = store.id
    return owner, ws, sid


def _referral_actions(draft, sid, approval=True):
    referral = draft["types"]["referral"]
    referral["properties"]["note"] = {"type": "text"}
    referral["mappings"] = [{"data_source_id": sid, "table": "refs",
                             "columns": {"id": "ref_id", "patient": "mrn", "status": "status", "note": "note"}}]
    referral["actions"] = [
        {"name": "close", "label": "Close referral", "kind": "update", "set": {"status": "closed"}, "approval": approval},
        {"name": "add_note", "kind": "update", "inputs": [{"property": "note", "required": True}], "approval": False},
        {"name": "new_referral", "kind": "create", "inputs": [{"property": "id", "required": True},
                                                             {"property": "patient", "required": True}],
         "set": {"status": "open"}}]
    return draft


def _publish(client, owner, ws, change):
    current = _get(client, owner, ws).json()
    saved = _save(client, owner, ws, change(current["draft"]), current["updated_at"])
    assert saved.status_code == 200, saved.text
    r = client.post(f"/workspaces/{ws}/ontology/publish", json={"base_updated_at": saved.json()["updated_at"]},
                    headers=_headers(owner))
    assert r.status_code == 200, r.text
    return r.json()


def test_publishing_actions_on_a_store_makes_their_columns_writable(client):
    owner, ws, sid = _store_with_referrals(client, "writable")
    _publish(client, owner, ws, lambda d: _referral_actions(d, sid))
    with SessionLocal() as db:
        writable = db.get(DataSourceRecord, sid).dictionary["writable"]["refs"]
    assert writable["key"] == "ref_id" and sorted(writable["update"]) == ["note", "status"]
    assert sorted(writable["insert"]) == ["mrn", "ref_id", "status"] and writable.get("approval", True) is True
    _publish(client, owner, ws, lambda d: (d["types"]["referral"].pop("actions"), d)[1])  # actions removed
    with SessionLocal() as db:
        assert "refs" not in (db.get(DataSourceRecord, sid).dictionary.get("writable") or {})


def test_actions_on_a_company_database_without_a_write_login_warn(client, company_db):  # noqa: F811
    owner, ws, source, _ = _team(client, "actwarn", company_db)

    def change(draft):
        draft = _map_customer(draft, source["id"])
        draft["types"]["loan"]["properties"]["status"] = {"type": "text"}
        draft["types"]["loan"]["mappings"][0]["columns"]["status"] = "status"
        draft["types"]["loan"]["actions"] = [{"name": "approve", "kind": "update", "set": {"status": "approved"}}]
        return draft
    view = _publish(client, owner, ws, change)
    assert any("write login" in w and "approve" in w for w in view["warnings"])
    with SessionLocal() as db:  # nothing is opened up on a company's own database
        assert "writable" not in (db.get(DataSourceRecord, source["id"]).dictionary or {})


def test_a_draft_action_on_an_unmapped_property_still_loads(client, company_db):  # noqa: F811
    owner, ws, source, _ = _team(client, "actdraft", company_db)
    with SessionLocal() as db:
        db.get(DataSourceRecord, source["id"]).encrypted_write_url = "x"
        db.commit()
    current = _get(client, owner, ws).json()
    draft = _map_customer(current["draft"], source["id"])
    draft["types"]["loan"]["properties"]["status"] = {"type": "text"}  # not mapped yet
    draft["types"]["loan"]["actions"] = [{"name": "approve", "kind": "update", "set": {"status": "approved"}}]
    saved = _save(client, owner, ws, draft, current["updated_at"])
    assert saved.status_code == 200, saved.text
    view = _get(client, owner, ws)
    assert view.status_code == 200, view.text
    assert any("status" in w and "mapped" in w for w in view.json()["warnings"])
