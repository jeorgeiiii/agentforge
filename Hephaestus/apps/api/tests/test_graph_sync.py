"""Copying the published ontology into HelixDB (HelixDB slice, task 3). Runs against the in-memory graph store."""
import uuid

import pytest

from app.config import get_settings
from app.db import SessionLocal
from app.models import DataSourceRecord
from app.services import embeddings, graph_sync, helix
from tests.test_api import _headers, _signup
from tests.test_ontology import _get, _save

PATIENTS = b"mrn,name,city\nP-1,Asha Sharma,Indore\nP-2,Ravi Kumar,Bhopal\n"
REFERRALS = (b"ref_id,patient_id,doctor_id,status,reason\n"
             b"R-1,P-1,D-1,open,angina and chest discomfort on exertion\n"
             b"R-2,P-1,D-2,closed,knee pain after a fall\n"
             b"R-3,P-2,D-1,open,routine eye check\n")
DOCTORS = b"doc_id,name,specialty\nD-1,Dr. Mehta,Cardiology\nD-2,Dr. Rao,Orthopaedics\n"
TASKS = b"task_id,doctor_id,title,status\nT-1,D-1,Call back about the ECG,pending\nT-2,D-2,Sign the letter,done\n"


def _store(db, uid, ws, name, tables):
    from app.services import data_stores, store_import
    store = data_stores.provision_duckdb(db, uid, ws, name=name)
    for table, data in tables.items():
        store_import.import_file(db, uid, store.id, filename=f"{table}.csv", table=table, data=data)
    return store.id


def demo_definition(main, doctors_db=None):
    doctors_db = doctors_db or main
    return {
        "types": {
            "patient": {"key": "id", "properties": {"id": {"type": "id"}, "name": {"type": "text", "mask": "initials"},
                                                    "city": {"type": "text", "label": "City"}},
                        "mappings": [{"data_source_id": main, "table": "patients",
                                      "columns": {"id": "mrn", "name": "name", "city": "city"}}]},
            "referral": {"key": "id", "properties": {"id": {"type": "id"}, "patient": {"type": "id"},
                                                     "doctor": {"type": "id"}, "status": {"type": "text"},
                                                     "reason": {"type": "text", "label": "Reason"}},
                         "mappings": [{"data_source_id": main, "table": "referrals",
                                       "columns": {"id": "ref_id", "patient": "patient_id", "doctor": "doctor_id",
                                                   "status": "status", "reason": "reason"}}]},
            "doctor": {"key": "id", "properties": {"id": {"type": "id"}, "name": {"type": "text"},
                                                   "specialty": {"type": "text"}},
                       "mappings": [{"data_source_id": doctors_db, "table": "doctors",
                                     "columns": {"id": "doc_id", "name": "name", "specialty": "specialty"}}]},
            "task": {"key": "id", "properties": {"id": {"type": "id"}, "doctor": {"type": "id"},
                                                 "title": {"type": "text"}, "status": {"type": "text"}},
                     "mappings": [{"data_source_id": main, "table": "tasks",
                                   "columns": {"id": "task_id", "doctor": "doctor_id", "title": "title",
                                               "status": "status"}}]},
        },
        "links": [{"name": "referral_patient", "from": "referral", "to": "patient", "via": "patient"},
                  {"name": "referral_doctor", "from": "referral", "to": "doctor", "via": "doctor"},
                  {"name": "task_doctor", "from": "task", "to": "doctor", "via": "doctor"}],
    }


def publish(client, owner, ws, definition):
    current = _get(client, owner, ws).json()
    saved = _save(client, owner, ws, definition, current["updated_at"])
    assert saved.status_code == 200, saved.text
    r = client.post(f"/workspaces/{ws}/ontology/publish", json={"base_updated_at": saved.json()["updated_at"]},
                    headers=_headers(owner))
    assert r.status_code == 200, r.text
    return r


@pytest.fixture
def memory_graph(monkeypatch):
    monkeypatch.setattr(get_settings(), "helix_url", "memory://")
    monkeypatch.setattr(get_settings(), "knowledge_embeddings", "hash")
    store = helix.MemoryGraph()
    monkeypatch.setitem(helix._stores, "memory://", store)
    ran = []
    monkeypatch.setattr(graph_sync, "schedule", lambda ws: (ran.append(ws), _sync(ws)))
    store.ran = ran
    return store


def _sync(ws):
    with SessionLocal() as db:
        return graph_sync.sync_workspace(db, ws)


@pytest.fixture
def demo(client, memory_graph, request):
    """(owner token, user id, workspace, main store id, doctors store id or None) with the demo published."""
    owner = _signup(client, f"g{uuid.uuid4().hex[:10]}@graph.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    uid = client.get("/auth/me", headers=_headers(owner)).json()["id"]
    split = getattr(request, "param", False)
    with SessionLocal() as db:
        tables = {"patients": PATIENTS, "referrals": REFERRALS, "tasks": TASKS}
        if not split:
            tables["doctors"] = DOCTORS
        main = _store(db, uid, ws, "Front desk", tables)
        doctors = _store(db, uid, ws, "Doctors", {"doctors": DOCTORS}) if split else None
    publish(client, owner, ws, demo_definition(main, doctors))
    return owner, uid, ws, main, doctors


def test_publish_syncs_nodes_edges_and_vectors(demo, memory_graph):
    _, _, ws, _, _ = demo
    assert ws in memory_graph.ran
    with SessionLocal() as db:
        status = graph_sync.status(db, ws)
    assert status["status"] == "done" and status["counts"] == {"patient": 2, "referral": 3, "doctor": 2, "task": 2}
    assert memory_graph.neighbours(ws, "referral_patient", "patient", ["P-1"], "in") == {"P-1": ["R-1", "R-2"]}
    assert memory_graph.neighbours(ws, "task_doctor", "doctor", ["D-1"], "in") == {"D-1": ["T-1"]}
    referral = memory_graph.nodes[(ws, "referral", "R-1")]
    assert referral["vector"] and referral["text_hash"]
    assert memory_graph.nodes[(ws, "patient", "P-1")]["vector"]  # city is searchable; the masked name is not


def test_masked_text_is_never_embedded(client, memory_graph, monkeypatch):
    seen = []
    real = embeddings.embed
    monkeypatch.setattr(embeddings, "embed", lambda texts: (seen.extend(texts), real(texts))[1])
    owner = _signup(client, f"g{uuid.uuid4().hex[:10]}@graph.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    uid = client.get("/auth/me", headers=_headers(owner)).json()["id"]
    with SessionLocal() as db:
        main = _store(db, uid, ws, "Front desk", {"patients": PATIENTS, "referrals": REFERRALS, "doctors": DOCTORS,
                                                   "tasks": TASKS})
    publish(client, owner, ws, demo_definition(main))
    assert seen and not any("Sharma" in t or "Asha" in t for t in seen)
    assert any("City: Indore" in t for t in seen) and any("Reason: angina" in t for t in seen)


def test_resync_embeds_only_changed_text_and_drops_gone_rows(demo, memory_graph, monkeypatch):
    from app.services import data_stores
    _, _, ws, main, _ = demo
    with SessionLocal() as db:
        with data_stores.open_duckdb(db.get(DataSourceRecord, main), write=True) as conn:
            conn.execute("update referrals set reason = 'shortness of breath' where ref_id = 'R-3'")
            conn.execute("delete from tasks where task_id = 'T-2'")
    seen = []
    real = embeddings.embed
    monkeypatch.setattr(embeddings, "embed", lambda texts: (seen.extend(texts), real(texts))[1])
    _sync(ws)
    assert len(seen) == 1 and "shortness of breath" in seen[0]
    assert (ws, "task", "T-2") not in memory_graph.nodes


@pytest.mark.parametrize("demo", [True], indirect=True)
def test_links_across_databases(demo, memory_graph):
    _, _, ws, _, doctors = demo
    assert doctors is not None
    assert memory_graph.neighbours(ws, "referral_doctor", "doctor", ["D-1"], "in") == {"D-1": ["R-1", "R-3"]}


def test_cap_marks_type_capped(demo, memory_graph, monkeypatch):
    _, _, ws, _, _ = demo
    monkeypatch.setattr(get_settings(), "helix_max_records_per_type", 2)
    record = _sync(ws)
    assert "referral" in record.capped and record.counts["referral"] == 2


def test_publish_succeeds_when_helix_is_down(client, memory_graph, monkeypatch):
    monkeypatch.setattr(memory_graph, "healthy", lambda: False)
    owner = _signup(client, f"g{uuid.uuid4().hex[:10]}@graph.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    uid = client.get("/auth/me", headers=_headers(owner)).json()["id"]
    with SessionLocal() as db:
        main = _store(db, uid, ws, "Front desk", {"patients": PATIENTS, "referrals": REFERRALS, "doctors": DOCTORS,
                                                   "tasks": TASKS})
    publish(client, owner, ws, demo_definition(main))  # 200
    with SessionLocal() as db:
        assert graph_sync.status(db, ws)["status"] == "unavailable"


def test_a_failing_type_keeps_its_old_copy(demo, memory_graph, monkeypatch):
    _, _, ws, _, _ = demo
    real = graph_sync._read_rows

    def broken(db, ws_, type_name, *args, **kwargs):
        if type_name == "task":
            raise RuntimeError("database unreachable")
        return real(db, ws_, type_name, *args, **kwargs)
    monkeypatch.setattr(graph_sync, "_read_rows", broken)
    record = _sync(ws)
    assert "task" in record.failed and (ws, "task", "T-1") in memory_graph.nodes
    assert record.status == "done" and record.counts["referral"] == 3


def test_mask_change_marks_the_type_stale(client, demo, memory_graph):
    owner, _, ws, main, _ = demo
    with SessionLocal() as db:
        from app.services.objects import _published
        assert graph_sync.stale_types(db, ws, _published(db, ws)) == set()
        dictionary = dict(db.get(DataSourceRecord, main).dictionary or {})
    memory_graph.ran.clear()
    old_hash = memory_graph.nodes[(ws, "referral", "R-1")]["text_hash"]
    dictionary["masking"] = {**(dictionary.get("masking") or {}), "reason": "hide"}
    # the schedule hook would re-sync at once; hold it to see the stale state first
    with pytest.MonkeyPatch.context() as m:
        m.setattr(graph_sync, "schedule", lambda w: memory_graph.ran.append(w))
        r = client.patch(f"/data-sources/{main}", json={"dictionary": dictionary}, headers=_headers(owner))
        assert r.status_code == 200, r.text
    assert memory_graph.ran == [ws]
    with SessionLocal() as db:
        from app.services.objects import _published
        assert graph_sync.stale_types(db, ws, _published(db, ws)) == {"referral"}
    _sync(ws)
    with SessionLocal() as db:
        from app.services.objects import _published
        assert graph_sync.stale_types(db, ws, _published(db, ws)) == set()
        assert memory_graph.nodes[(ws, "referral", "R-1")]["text_hash"] != old_hash  # the reason left the text


def test_deleting_a_store_or_workspace_removes_its_nodes(client, demo, memory_graph):
    owner, _, ws, main, _ = demo
    r = client.request("DELETE", f"/data-sources/{main}", json={"confirm_name": "Front desk"}, headers=_headers(owner))
    assert r.status_code in (200, 204), r.text
    assert not [n for n in memory_graph.nodes if n[0] == ws]


# --- final review fixes ---------------------------------------------------------------------------------------

def test_a_type_no_longer_mapped_loses_its_nodes(client, demo, memory_graph):
    owner, _, ws, main, _ = demo
    definition = demo_definition(main)
    definition["types"]["task"]["mappings"] = []
    definition["links"] = [l for l in definition["links"] if l["name"] != "task_doctor"]
    current = _get(client, owner, ws).json()
    saved = _save(client, owner, ws, definition, current["updated_at"])
    assert saved.status_code == 200, saved.text
    client.post(f"/workspaces/{ws}/ontology/publish", json={"base_updated_at": saved.json()["updated_at"]},
                headers=_headers(owner))
    _sync(ws)
    assert not [n for n in memory_graph.nodes if n[0] == ws and n[1] == "task"]


def test_deleted_workspaces_are_not_refreshed_or_synced(demo, memory_graph):
    from app.models import WorkspaceRecord
    from app.services.common import now_utc
    _, _, ws, _, _ = demo
    with SessionLocal() as db:
        assert ws in graph_sync.workspaces_to_refresh(db)
        db.get(WorkspaceRecord, ws).deleted_at = now_utc()
        db.commit()
        assert ws not in graph_sync.workspaces_to_refresh(db)
    memory_graph.nodes.clear()
    _sync(ws)
    assert not [n for n in memory_graph.nodes if n[0] == ws]


def test_null_keys_do_not_restart_paging(demo, memory_graph, monkeypatch):
    from app.services import data_stores
    _, _, ws, main, _ = demo
    with SessionLocal() as db:
        record = db.get(DataSourceRecord, main)
        record.max_rows = 4  # the first page ends with the NULL-key row
        db.commit()
        with data_stores.open_duckdb(record, write=True) as conn:
            conn.execute("insert into referrals values (NULL, 'P-1', 'D-1', 'open', 'no key')")
    monkeypatch.setattr(get_settings(), "helix_max_records_per_type", 50)
    record = _sync(ws)
    assert record.counts["referral"] == 3 and "referral" not in record.capped


def test_syncs_run_one_at_a_time_on_one_worker(monkeypatch):
    import threading
    import time
    monkeypatch.setattr(get_settings(), "helix_url", "memory://")
    seen, done = [], threading.Event()

    def fake(db, ws):
        seen.append((ws, threading.current_thread().name, time.monotonic()))
        time.sleep(0.05)
        if len(seen) == 3:
            done.set()
    monkeypatch.setattr(graph_sync, "sync_workspace", fake)
    for ws in (901, 902, 903):
        graph_sync.schedule(ws)
    assert done.wait(5)
    assert [s[0] for s in seen] == [901, 902, 903] and len({s[1] for s in seen}) == 1
    assert all(b[2] - a[2] >= 0.045 for a, b in zip(seen, seen[1:]))  # one after another, not at once
