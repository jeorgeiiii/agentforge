"""Object requests (ontology slice 3a): find / get / related by name, compiled to one safe read-only query."""
import uuid

import pytest

from app.db import SessionLocal
from app.services import objects
from app.services.common import Forbidden, ServiceError
from tests.test_api import _headers
from tests.test_data_sources import _owner_with_source, company_db  # noqa: F401
from tests.test_ontology import _get, _map_customer, _save
from tests.test_data_stores import pg_admin_url, pg_stores  # noqa: F401

TYPES = ["customer", "loan"]


@pytest.fixture
def published(client, company_db):  # noqa: F811
    owner, ws, source = _owner_with_source(client, f"owner{uuid.uuid4().hex[:10]}@objects.test", company_db)
    current = _get(client, owner, ws).json()
    draft = _map_customer(current["draft"], source["id"])
    draft["types"]["loan"]["properties"]["status"] = {"type": "text"}
    draft["types"]["loan"]["mappings"][0]["columns"]["status"] = "status"
    saved = _save(client, owner, ws, draft, current["updated_at"]).json()
    r = client.post(f"/workspaces/{ws}/ontology/publish", json={"base_updated_at": saved["updated_at"]},
                    headers=_headers(owner))
    assert r.status_code == 200, r.text
    return owner, ws, source


def _run(ws, request, types=TYPES):
    with SessionLocal() as db:
        return objects.run_request(db, ws, request, types)


def test_find_with_operators(published):
    _, ws, _ = published
    rows = _run(ws, {"action": "find", "type": "customer", "filters": [{"property": "id", "op": "<=", "value": 3}],
                     "order": "-id"})["rows"]
    assert [r["id"] for r in rows] == [3, 2, 1] and set(rows[0]) == {"id", "name", "email"}
    assert _run(ws, {"action": "find", "type": "customer",
                     "filters": [{"property": "name", "op": "contains", "value": "omer 1"}]})["row_count"] == 11
    assert _run(ws, {"action": "find", "type": "customer",
                     "filters": [{"property": "id", "op": "in", "value": [4, 5, 99]}]})["row_count"] == 2
    assert _run(ws, {"action": "find", "type": "customer", "filters": {"id": 7}})["rows"][0]["id"] == 7  # shorthand
    assert _run(ws, {"action": "find", "type": "loan",
                     "filters": [{"property": "status", "op": "is_null", "value": False}]})["row_count"] == 1


def test_contains_treats_wildcards_as_text(published):
    _, ws, _ = published
    assert _run(ws, {"action": "find", "type": "customer",
                     "filters": [{"property": "name", "op": "contains", "value": "%"}]})["row_count"] == 0


def test_get_and_related_both_ways(published):
    _, ws, _ = published
    loan = _run(ws, {"action": "get", "type": "loan", "key": 1})
    assert loan["rows"] == [{"id": 1, "principal": 5000, "customer": 1, "status": "rejected"}]
    owner_of_loan = _run(ws, {"action": "related", "type": "loan", "key": 1, "link": "loan_customer"})
    assert owner_of_loan["type"] == "customer" and owner_of_loan["rows"][0]["id"] == 1
    loans_of_customer = _run(ws, {"action": "related", "type": "customer", "key": 1, "link": "loan_customer"})
    assert loans_of_customer["type"] == "loan" and [r["id"] for r in loans_of_customer["rows"]] == [1]


def test_masks_apply(published):
    _, ws, _ = published
    row = _run(ws, {"action": "get", "type": "customer", "key": 2})["rows"][0]
    assert row["email"] != "c2@bank.test"


@pytest.mark.parametrize("request_", [
    {"action": "find", "type": "customer", "filters": [{"property": "name; drop table customers", "op": "=", "value": 1}]},
    {"action": "find", "type": "customer", "filters": [{"property": "id", "op": "= 1 or 1=1 --", "value": 1}]},
    {"action": "find", "type": "customer", "order": "id; delete from customers"},
    {"action": "find", "type": "customer", "filters": [{"property": "id", "op": "in", "value": list(range(501))}]},
    {"action": "find", "type": "customer", "filters": [{"property": "id", "op": "in", "value": "1,2"}]},
    {"action": "explode", "type": "customer"},
    {"action": "related", "type": "customer", "key": 1, "link": "nope"},
    {"action": "find", "type": "product"},  # not mapped anywhere
])
def test_bad_requests_are_refused(published, request_):
    _, ws, _ = published
    types = TYPES + ["product"]
    with pytest.raises(ServiceError) as error:
        _run(ws, request_, types)
    assert not isinstance(error.value, Forbidden) and error.value.status_code == 422


def test_values_are_bound_not_pasted(published):
    _, ws, _ = published
    hostile = "x' or '1'='1"
    assert _run(ws, {"action": "find", "type": "customer", "filters": {"name": hostile}})["row_count"] == 0
    assert _run(ws, {"action": "find", "type": "customer"})["row_count"] == 30  # the table is still there


def test_only_the_blocks_types(published):
    _, ws, _ = published
    with pytest.raises(Forbidden):
        _run(ws, {"action": "find", "type": "loan"}, types=["customer"])
    with pytest.raises(Forbidden):  # following a link to a type the block may not read
        _run(ws, {"action": "related", "type": "customer", "key": 1, "link": "loan_customer"}, types=["customer"])


def test_limit_is_capped_by_the_database(client, published):
    owner, ws, source = published
    client.patch(f"/data-sources/{source['id']}", json={"max_rows": 7}, headers=_headers(owner))
    result = _run(ws, {"action": "find", "type": "customer", "limit": 100000})
    assert result["row_count"] == 7


def test_try_route_and_internal_route(client, published):
    owner, ws, _ = published
    tried = client.post(f"/workspaces/{ws}/ontology/try", json={"request": {"action": "get", "type": "customer", "key": 3}},
                        headers=_headers(owner))
    assert tried.status_code == 200 and tried.json()["rows"][0]["id"] == 3
    from app.models import GraphRecord, RunRecord
    with SessionLocal() as db:
        graph = GraphRecord(name="g", definition={"nodes": [], "edges": []}, workspace_id=ws)
        db.add(graph)
        db.flush()
        db.add(RunRecord(graph_id=graph.id, workflow_id=f"obj-run-{ws}", status="running", input={}, trigger_kind="manual"))
        db.commit()
    internal = client.post(f"/internal/ontology/objects?workflow_id=obj-run-{ws}",
                           json={"request": {"action": "find", "type": "loan"}, "types": ["loan"]},
                           headers={"X-Internal-Token": "test-internal-token"})
    assert internal.status_code == 200 and internal.json()["row_count"] == 1
    assert client.post(f"/internal/ontology/objects?workflow_id=obj-run-{ws}",
                       json={"request": {"action": "find", "type": "loan"}, "types": ["loan"]}).status_code in (401, 403)


def test_describe_tells_the_ai_what_it_can_ask(published):
    _, ws, _ = published
    result = _run(ws, {"action": "describe", "type": "loan"})
    assert result["type"] == "loan" and result["key"] == "id"
    assert set(result["properties"]) >= {"id", "principal", "customer", "status"}
    assert result["links"] == [{"name": "loan_customer", "to": "customer", "via": "customer", "direction": "to one"}]


def test_sensitive_types_need_a_covered_ai_key(client, published):
    owner, ws, _ = published
    key = client.post("/credentials", json={"name": "plain", "type": "api_key", "workspace_id": ws,
                                             "data": {"api_key": "sk-test-123456789"}}, headers=_headers(owner)).json()
    nodes = [{"id": "start", "type": "start", "config": {}},
             {"id": "ob", "type": "objects", "config": {"types": ["customer"], "request": {"action": "find", "type": "customer"}}},
             {"id": "ai", "type": "llm", "config": {"prompt": "x", "model": "gpt-x", "credential_id": key["id"]}},
             {"id": "end", "type": "end", "config": {}}]
    edges = [{"source": "start", "target": "ob"}, {"source": "ob", "target": "ai"}, {"source": "ai", "target": "end"}]
    gid = client.post("/graphs", json={"name": "g", "workspace_id": ws, "definition": {"nodes": nodes, "edges": edges}},
                      headers=_headers(owner)).json()["id"]
    r = client.post(f"/graphs/{gid}/runs", json={"input": {}}, headers=_headers(owner))
    assert r.status_code == 422 and "customer" in r.json()["detail"]  # email is a sensitive property
    card = client.get(f"/graphs/{gid}/card", headers=_headers(owner)).json()
    assert {"kind": "objects", "name": "customer", "access": "read"} in card["data_scope"]


# ----------------------------------------------------------------- final review fixes
from app.models import AuditEventRecord, DataSourceRecord  # noqa: E402
from app.services import ontology as ontology_svc  # noqa: E402


def _republish(client, owner, ws, change):
    current = _get(client, owner, ws).json()
    draft = current["draft"]
    change(draft)
    saved = _save(client, owner, ws, draft, current["updated_at"])
    assert saved.status_code == 200, saved.text
    r = client.post(f"/workspaces/{ws}/ontology/publish", json={"base_updated_at": saved.json()["updated_at"]},
                    headers=_headers(owner))
    assert r.status_code == 200, r.text
    return r.json()


def _run_on(client, owner, ws, request):
    r = client.post(f"/workspaces/{ws}/ontology/try", json={"request": request}, headers=_headers(owner))
    assert r.status_code == 200, r.text
    return r.json()


def test_describe_works_through_both_routes(client, published):
    owner, ws, _ = published
    assert _run_on(client, owner, ws, {"action": "describe", "type": "customer"})["key"] == "id"
    from app.models import GraphRecord, RunRecord
    with SessionLocal() as db:
        graph = GraphRecord(name="g", definition={"nodes": [], "edges": []}, workspace_id=ws)
        db.add(graph)
        db.flush()
        db.add(RunRecord(graph_id=graph.id, workflow_id=f"desc-{ws}", status="running", input={}, trigger_kind="manual"))
        db.commit()
    r = client.post(f"/internal/ontology/objects?workflow_id=desc-{ws}", headers={"X-Internal-Token": "test-internal-token"},
                    json={"request": {"action": "describe", "type": "loan"}, "types": ["loan"]})
    assert r.status_code == 200 and r.json()["type"] == "loan"


def test_a_masked_property_on_an_expression_is_masked(client, published):
    owner, ws, _ = published

    def change(draft):
        draft["types"]["customer"]["properties"]["label"] = {"type": "text", "mask": "initials"}
        draft["types"]["customer"]["mappings"][0]["columns"]["label"] = "name || ' (' || email || ')'"
        draft["types"]["customer"]["properties"]["shout"] = {"type": "text", "mask": "initials"}
        draft["types"]["customer"]["mappings"][0]["columns"]["shout"] = "upper(name)"
    _republish(client, owner, ws, change)
    shout = _run_on(client, owner, ws, {"action": "get", "type": "customer", "key": 2})["rows"][0]["shout"]
    assert shout == "C."  # the property's own mask applies to an expression too
    row = _run_on(client, owner, ws, {"action": "get", "type": "customer", "key": 2})["rows"][0]
    assert row["label"] == "[hidden]"  # it mentions email, which the database masks: hidden beats initials
    assert "c2@bank.test" not in str(row) and row["name"] == "Customer 2"  # name has no mask; email does


def test_an_expression_over_a_masked_column_is_hidden(client, published):
    owner, ws, _ = published

    def change(draft):
        draft["types"]["customer"]["properties"]["contact"] = {"type": "text"}
        draft["types"]["customer"]["mappings"][0]["columns"]["contact"] = "upper(email)"
    _republish(client, owner, ws, change)
    row = _run_on(client, owner, ws, {"action": "get", "type": "customer", "key": 2})["rows"][0]
    assert row["contact"] == "[hidden]"


def test_masks_apply_exactly(client, published):
    owner, ws, _ = published
    row = _run_on(client, owner, ws, {"action": "get", "type": "customer", "key": 2})["rows"][0]
    assert row["email"] != "c2@bank.test" and "bank.test" not in str(row["email"])


def test_the_owners_stricter_mask_wins(client, company_db):  # noqa: F811
    owner, ws, source = _owner_with_source(client, f"strict{uuid.uuid4().hex[:8]}@objects.test", company_db)
    client.patch(f"/data-sources/{source['id']}", headers=_headers(owner),
                 json={"dictionary": {"masking": {"name": "hide"}}})
    current = _get(client, owner, ws).json()  # the ontology is created now, from the dictionary
    draft = _map_customer(current["draft"], source["id"])
    draft["types"]["customer"]["properties"]["name"]["mask"] = "initials"  # weaker than the owner's "hide"
    saved = _save(client, owner, ws, draft, current["updated_at"]).json()
    client.post(f"/workspaces/{ws}/ontology/publish", json={"base_updated_at": saved["updated_at"]}, headers=_headers(owner))
    with SessionLocal() as db:
        assert db.get(DataSourceRecord, source["id"]).dictionary["masking"]["name"] == "hide"
    assert _run_on(client, owner, ws, {"action": "get", "type": "customer", "key": 1})["rows"][0]["name"] == "[hidden]"


def test_version_one_masks_are_active_at_once(client, company_db):  # noqa: F811
    owner, ws, source = _owner_with_source(client, f"v1{uuid.uuid4().hex[:8]}@objects.test", company_db)
    client.patch(f"/data-sources/{source['id']}", headers=_headers(owner), json={"dictionary": {
        "concepts": {"patient": {"table": "customers", "columns": {"id": "id", "name": "name", "phone": "email"}}}}})
    with SessionLocal() as db:  # the dictionary was saved before the ontology existed; creating it applies the seed's masks
        ontology_svc.ensure_for_workspace(db, ws)
        masking = db.get(DataSourceRecord, source["id"]).dictionary.get("masking") or {}
    assert masking == {"name": "initials", "email": "last4"}
    row = _run_on(client, owner, ws, {"action": "get", "type": "patient", "key": 3})["rows"][0]
    assert row["name"] == "C."  # the seed's initials mask on patient.name
    assert row["phone"] != "c3@bank.test" and "c3@bank" not in str(row["phone"])  # last4


def test_workflow_reads_of_sensitive_databases_are_audited(client, published):
    owner, ws, source = published
    from app.models import GraphRecord, RunRecord
    with SessionLocal() as db:
        graph = GraphRecord(name="g", definition={"nodes": [], "edges": []}, workspace_id=ws)
        db.add(graph)
        db.flush()
        db.add(RunRecord(graph_id=graph.id, workflow_id=f"aud-{ws}", status="running", input={}, trigger_kind="manual"))
        db.commit()
    r = client.post(f"/internal/ontology/objects?workflow_id=aud-{ws}", headers={"X-Internal-Token": "test-internal-token"},
                    json={"request": {"action": "related", "type": "loan", "key": 1, "link": "loan_customer"},
                          "types": ["loan", "customer"]})
    assert r.status_code == 200
    with SessionLocal() as db:
        reads = db.query(AuditEventRecord).filter_by(workspace_id=ws, action="data_source.workflow_query").all()
        assert len(reads) == 2 and all("sql" in e.details and "by" in e.details for e in reads)


def test_contains_on_numbers_and_the_mysql_dialect(published):
    _, ws, _ = published
    assert _run(ws, {"action": "find", "type": "customer",
                     "filters": [{"property": "id", "op": "contains", "value": "1"}]})["row_count"] == 12
    record = DataSourceRecord(id=1, name="m", kind="mysql", max_rows=50)
    sql, params, _ = objects.compile_find(record, {"table": "t", "columns": {"id": "id"}}, "x",
                                          [{"property": "id", "op": "contains", "value": "5_%!"}], None, None)
    assert "ESCAPE '!'" in sql and "CAST(`id` AS CHAR)" in sql and "\\" not in sql
    assert params["p0"] == "%5!_!%!!%"


def test_contains_on_numbers_in_postgres(client, pg_stores):  # noqa: F811
    from app.services import data_stores, store_import
    from tests.test_data_stores import _owner
    uid, ws = _owner(client, f"pgc{uuid.uuid4().hex[:8]}@objects.test")
    with SessionLocal() as db:
        store = data_stores.provision_postgres(db, uid, ws, name="Clinic")
        store_import.import_file(db, uid, store.id, data=b"id,name\n11,Asha\n25,Ravi\n", filename="p.csv", table="pts")
        sid = store.id
        record = ontology_svc.ensure_for_workspace(db, ws)
        draft = ontology_svc.published_definition(db, record)
        draft["types"]["patient"]["mappings"] = [{"data_source_id": sid, "table": "pts", "columns": {"id": "id", "name": "name"}}]
        ontology_svc._publish_definition(db, uid, record, draft, "test")
        rows = objects.run_request(db, ws, {"action": "find", "type": "patient",
                                            "filters": [{"property": "id", "op": "contains", "value": "1"}]}, ["patient"])
    assert rows["row_count"] == 1 and rows["rows"][0]["name"] == "A.", rows


def test_rollback_after_a_database_is_deleted(client, published):
    owner, ws, source = published
    assert client.delete(f"/data-sources/{source['id']}", headers=_headers(owner)).status_code == 204
    view = _get(client, owner, ws).json()
    assert all(not t["mappings"] for t in view["draft"]["types"].values())  # the draft lost the dead mappings
    r = client.post(f"/workspaces/{ws}/ontology/rollback/2", headers=_headers(owner))
    assert r.status_code == 200, r.text
    versions = client.get(f"/workspaces/{ws}/ontology/versions", headers=_headers(owner)).json()
    assert "no longer exist" in versions[0]["note"]


def test_upgrade_keeps_unusual_dictionary_names(client, company_db):  # noqa: F811
    owner, ws, source = _owner_with_source(client, f"names{uuid.uuid4().hex[:8]}@objects.test", company_db)
    client.patch(f"/data-sources/{source['id']}", headers=_headers(owner), json={"dictionary": {"concepts": {
        "Customer Payment": {"table": "loans", "columns": {"DOB": "amount", "Due-Date": "status"}},
        "2fa_devices": {"table": "customers", "columns": {"id": "id"}}}}})
    with SessionLocal() as db:
        definition = ontology_svc.published_definition(db, ontology_svc.ensure_for_workspace(db, ws))
    payment = definition["types"]["customer_payment"]
    assert payment["mappings"][0]["columns"] == {"dob": "amount", "due_date": "status"}
    assert "c_2fa_devices" in definition["types"]


# --- masked properties: whole-value match only (HelixDB slice, decision 4) ---------------------------------------

def test_masked_property_whole_value_match_is_allowed(published):
    _, ws, _ = published
    rows = _run(ws, {"action": "find", "type": "customer",
                     "filters": [{"property": "email", "op": "=", "value": "c2@bank.test"}]})["rows"]
    assert [r["id"] for r in rows] == [2] and rows[0]["email"] != "c2@bank.test"


@pytest.mark.parametrize("op, value", [("contains", "c2"), ("!=", "x"), ("<", "d"), (">=", "c"),
                                       ("in", ["c2@bank.test", "c3@bank.test"]), ("is_null", False)])
def test_masked_property_partial_match_is_refused(published, op, value):
    _, ws, _ = published
    with pytest.raises(ServiceError, match="masked") as error:
        _run(ws, {"action": "find", "type": "customer", "filters": [{"property": "email", "op": op, "value": value}]})
    assert error.value.status_code == 422


def test_masked_property_in_a_search_group_is_refused(published):
    _, ws, _ = published
    with pytest.raises(ServiceError, match="masked"):
        _run(ws, {"action": "find", "type": "customer",
                  "filters": [{"any": [{"property": "name", "op": "contains", "value": "1"},
                                       {"property": "email", "op": "contains", "value": "c1"}]}]})


def test_masked_property_order_is_refused(published):
    _, ws, _ = published
    with pytest.raises(ServiceError, match="masked"):
        _run(ws, {"action": "find", "type": "customer", "order": "-email"})


def test_find_says_truncated_when_more_records_exist(published):
    """30 customers: a find cut off by its limit must say so, or an agent believes it has them all."""
    _, ws, _ = published
    cut = _run(ws, {"action": "find", "type": "customer", "limit": 5})
    assert cut["row_count"] == 5 and cut["truncated"] is True
    exact = _run(ws, {"action": "find", "type": "customer", "filters": [{"property": "id", "op": "<=", "value": 5}],
                      "limit": 5})
    assert exact["row_count"] == 5 and exact["truncated"] is False   # exactly the limit: nothing more
    everything = _run(ws, {"action": "find", "type": "customer", "limit": 100})
    assert everything["row_count"] == 30 and everything["truncated"] is False
    many = _run(ws, {"action": "related", "type": "customer", "key": 1, "link": "loan_customer", "limit": 1})
    assert many["row_count"] <= 1


def test_column_names_with_spaces_are_quoted_not_run_as_expressions():
    """Real columns like "Academic Year" or "Free Meal Count (K-12)" are names; other values stay expressions."""
    from app.models import DataSourceRecord

    record = DataSourceRecord(id=1, name="s", kind="sqlite", max_rows=200, schema_cache={"tables": [
        {"name": "frpm", "columns": [{"name": "CDSCode"}, {"name": "Academic Year"}, {"name": "Free Meal Count (K-12)"}]}]})
    assert objects._real_columns(record, "main.FRPM") == ["CDSCode", "Academic Year", "Free Meal Count (K-12)"]
    mapping = {"table": "frpm", "columns": {"code": "CDSCode", "year": "Academic Year", "meals": "Free Meal Count (K-12)",
                                            "double": "CDSCode * 2"},
               "_names": objects._real_columns(record, "frpm")}
    sql, params, rename = objects.compile_find(record, mapping, "frpm",
                                               [{"property": "year", "op": "=", "value": "2014-2015"}], "-meals", 10)
    assert '"Academic Year"' in sql and '"Free Meal Count (K-12)" DESC' in sql
    assert "(CDSCode * 2) AS" in sql                      # an owner-written expression is still an expression
    assert sql.endswith("LIMIT 11")                       # one more than wanted, to detect truncation
    assert rename["Academic Year"] == ["year"] and params["p0"] == "2014-2015"
    mysql = DataSourceRecord(id=2, name="m", kind="mysql", max_rows=200)
    assert objects._quote("Odd`name", "mysql") == "`Odd``name`" and objects._quote('a"b', "sqlite") == '"a""b"'
    assert objects._column({"columns": {"y": "Academic Year"}, "_names": ["Academic Year"]}, "y", "t", mysql.kind) \
        == "`Academic Year`"


def test_sorting_puts_empty_values_last_on_every_database():
    """'Largest first' must never return empty rows first (Postgres sorts NULLs first in DESC by default)."""
    from app.models import DataSourceRecord

    mapping = {"table": "t", "columns": {"id": "id", "score": "score"}}
    for kind in ("sqlite", "postgres"):
        record = DataSourceRecord(id=1, name="x", kind=kind, max_rows=50)
        sql, _, _ = objects.compile_find(record, mapping, "t", [], ["-score", "id"], 5)
        assert 'ORDER BY "score" DESC NULLS LAST, "id" NULLS LAST' in sql
    mysql = DataSourceRecord(id=2, name="m", kind="mysql", max_rows=50)
    sql, _, _ = objects.compile_find(mysql, mapping, "t", [], "-score", 5)
    assert "ORDER BY (`score` IS NULL), `score` DESC" in sql


def _all_pages(ws, request):
    rows, page, pages = [], None, 0
    while True:
        answer = _run(ws, {**request, **({"page": page} if page else {})})
        rows += answer["rows"]
        pages += 1
        page = answer.get("next_page")
        assert bool(page) == answer["truncated"]          # a marker exactly when more records exist
        if not page:
            return rows, pages


def test_paging_in_key_order_returns_every_record_once(published):
    _, ws, _ = published
    rows, pages = _all_pages(ws, {"action": "find", "type": "customer", "limit": 7})
    assert [r["id"] for r in rows] == list(range(1, 31)) and pages == 5   # 7+7+7+7+2, nothing skipped or repeated


def test_paging_with_a_custom_sort_keeps_that_order(published):
    _, ws, _ = published
    rows, _ = _all_pages(ws, {"action": "find", "type": "customer", "order": "-name", "limit": 7})
    names = [r["name"] for r in rows]
    assert len(rows) == 30 and len({r["id"] for r in rows}) == 30 and names == sorted(names, reverse=True)


def test_page_markers_cannot_be_reused_elsewhere_or_altered(published):
    _, ws, _ = published
    first = _run(ws, {"action": "find", "type": "customer", "limit": 5})
    with pytest.raises(ServiceError, match="another request"):
        _run(ws, {"action": "find", "type": "loan", "page": first["next_page"]})
    with pytest.raises(ServiceError, match="not valid"):
        _run(ws, {"action": "find", "type": "customer", "page": first["next_page"][:-6] + "AAAAAA"})
    with pytest.raises(ServiceError, match="different sort"):
        _run(ws, {"action": "find", "type": "customer", "order": "-name", "page": first["next_page"]})
    assert "next_page" not in _run(ws, {"action": "find", "type": "customer", "limit": 100})   # all fit: no marker
