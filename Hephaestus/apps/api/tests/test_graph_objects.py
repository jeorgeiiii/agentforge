"""search and connections on the Business objects block / agent tool (HelixDB slice, task 4)."""
import uuid

import pytest

from app.config import get_settings
from app.db import SessionLocal
from app.models import AuditEventRecord, DataSourceRecord
from app.services import objects
from app.services.common import Forbidden, ServiceError
from tests.test_api import _headers, _signup
from tests.test_graph_sync import (DOCTORS, PATIENTS, REFERRALS, TASKS, _store, _sync, demo, demo_definition,  # noqa: F401
                                   memory_graph, publish)

ALL = ["patient", "referral", "doctor", "task"]


def _run(ws, request, types=ALL, reads=None):
    with SessionLocal() as db:
        return objects.run_request(db, ws, request, types, reads)


def test_search_by_meaning(demo):
    _, _, ws, _, _ = demo
    result = _run(ws, {"action": "search", "type": "referral", "text": "angina chest"})
    assert result["rows"][0]["id"] == "R-1" and result["rows"][0]["_score"] > 0
    assert set(result["rows"][0]) >= {"id", "status", "reason"}


def test_search_keyword_hits_count_too(demo):
    _, _, ws, _, _ = demo
    keys = [r["id"] for r in _run(ws, {"action": "search", "type": "referral", "text": "knee pain"})["rows"]]
    assert "R-2" in keys


def test_search_filters_and_masked_rule(demo):
    _, _, ws, _, _ = demo
    rows = _run(ws, {"action": "search", "type": "referral", "text": "pain", "filters": {"status": "open"}})["rows"]
    assert rows and all(r["status"] == "open" for r in rows)
    with pytest.raises(ServiceError, match="masked") as error:
        _run(ws, {"action": "search", "type": "patient", "text": "Indore",
                  "filters": [{"property": "name", "op": "contains", "value": "Sh"}]})
    assert error.value.status_code == 422
    found = _run(ws, {"action": "search", "type": "patient", "text": "Indore",
                      "filters": [{"property": "name", "op": "=", "value": "Asha Sharma"}]})["rows"]
    assert [r["id"] for r in found] == ["P-1"] and found[0]["name"] == "A.S."  # whole-value match, masked back


def test_search_needs_text(demo):
    _, _, ws, _, _ = demo
    for text in ("", None, "x" * 501):
        with pytest.raises(ServiceError):
            _run(ws, {"action": "search", "type": "referral", "text": text})


def test_search_skips_keys_gone_from_the_source(demo):
    from app.services import data_stores
    _, _, ws, main, _ = demo
    with SessionLocal() as db:
        with data_stores.open_duckdb(db.get(DataSourceRecord, main), write=True) as conn:
            conn.execute("delete from referrals where ref_id = 'R-1'")
    keys = [r["id"] for r in _run(ws, {"action": "search", "type": "referral", "text": "angina chest"})["rows"]]
    assert "R-1" not in keys  # still in the graph copy until the next sync, but not at the source


def test_connections_three_steps(demo):
    _, _, ws, _, _ = demo
    result = _run(ws, {"action": "connections", "type": "patient", "key": "P-1",
                       "path": [{"link": "referral_patient", "filters": {"status": "open"}},
                                {"link": "referral_doctor"}, {"link": "task_doctor"}]})
    assert result["type"] == "task" and [r["id"] for r in result["rows"]] == ["T-1"]
    assert result["paths"] == [[["patient", "P-1"], ["referral", "R-1"], ["doctor", "D-1"], ["task", "T-1"]]]


def test_connections_one_step_both_directions(demo):
    _, _, ws, _, _ = demo
    referrals = _run(ws, {"action": "connections", "type": "patient", "key": "P-1",
                          "path": [{"link": "referral_patient"}]})
    assert sorted(r["id"] for r in referrals["rows"]) == ["R-1", "R-2"]
    patient = _run(ws, {"action": "connections", "type": "referral", "key": "R-3", "path": [{"link": "referral_patient"}]})
    assert [r["id"] for r in patient["rows"]] == ["P-2"] and patient["rows"][0]["name"] == "R.K."


def test_connections_refusals(demo):
    _, _, ws, _, _ = demo
    with pytest.raises(Forbidden):
        _run(ws, {"action": "connections", "type": "patient", "key": "P-1", "path": [{"link": "referral_patient"}]},
             types=["patient"])
    with pytest.raises(ServiceError) as error:
        _run(ws, {"action": "connections", "type": "patient", "key": "P-1", "path": [{"link": "referral_patient"}] * 4})
    assert error.value.status_code == 422
    with pytest.raises(ServiceError):
        _run(ws, {"action": "connections", "type": "patient", "key": "P-1", "path": [{"link": "task_doctor"}]})
    with pytest.raises(ServiceError):
        _run(ws, {"action": "connections", "type": "patient", "path": [{"link": "referral_patient"}]})
    assert _run(ws, {"action": "connections", "type": "patient", "key": "P-404",
                     "path": [{"link": "referral_patient"}]})["rows"] == []


def test_connections_stay_in_the_workspace(client, demo, memory_graph):
    _, _, ws, _, _ = demo
    other = _signup(client, f"o{uuid.uuid4().hex[:10]}@graph.test")
    ows = client.get("/workspaces", headers=_headers(other)).json()[0]["id"]
    oid = client.get("/auth/me", headers=_headers(other)).json()["id"]
    with SessionLocal() as db:
        main = _store(db, oid, ows, "Theirs", {"patients": PATIENTS, "referrals": REFERRALS.replace(b"angina", b"OTHERWS"),
                                                "doctors": DOCTORS, "tasks": TASKS})
    publish(client, other, ows, demo_definition(main))
    rows = _run(ws, {"action": "connections", "type": "patient", "key": "P-1", "path": [{"link": "referral_patient"}]})["rows"]
    assert all("OTHERWS" not in str(r) for r in rows)
    assert all("OTHERWS" not in str(r) for r in _run(ws, {"action": "search", "type": "referral", "text": "OTHERWS"})["rows"])


def test_graph_off_answers_503(demo, monkeypatch):
    _, _, ws, _, _ = demo
    monkeypatch.setattr(get_settings(), "helix_url", "")
    with pytest.raises(ServiceError) as error:
        _run(ws, {"action": "search", "type": "referral", "text": "pain"})
    assert error.value.status_code == 503
    assert error.value.message == "Graph search is not available right now; use find or related."
    assert _run(ws, {"action": "describe", "type": "referral"})["graph"] is False


def test_describe_says_graph_is_on(demo):
    _, _, ws, _, _ = demo
    assert _run(ws, {"action": "describe", "type": "referral"})["graph"] is True


def test_mask_change_blocks_search_until_resynced(client, demo, memory_graph, monkeypatch):
    from app.services import graph_sync
    owner, _, ws, main, _ = demo
    with SessionLocal() as db:
        dictionary = dict(db.get(DataSourceRecord, main).dictionary or {})
    dictionary["masking"] = {**(dictionary.get("masking") or {}), "reason": "hide"}
    monkeypatch.setattr(graph_sync, "schedule", lambda w: None)  # the sync hasn't run yet
    assert client.patch(f"/data-sources/{main}", json={"dictionary": dictionary}, headers=_headers(owner)).status_code == 200
    with pytest.raises(ServiceError, match="being updated") as error:
        _run(ws, {"action": "search", "type": "referral", "text": "angina"})
    assert error.value.status_code == 409
    _sync(ws)
    rows = _run(ws, {"action": "search", "type": "referral", "text": "angina"})["rows"]
    assert all(r.get("reason") == "[hidden]" for r in rows)
    assert "R-1" not in [r["id"] for r in rows[:1]] or rows[0]["_score"] == 0  # the hidden reason no longer matches


def test_results_are_masked_and_audited(client, demo):
    _, _, ws, _, _ = demo
    reads = []
    rows = _run(ws, {"action": "search", "type": "patient", "text": "Indore"}, reads=reads)["rows"]
    assert rows and all(r["name"] in ("A.S.", "R.K.") for r in rows)
    assert len(reads) == 1  # one field-access read, like find


# --- final review fixes ---------------------------------------------------------------------------------------

def _mask_patient_key(client, owner, ws, main):
    from tests.test_graph_sync import publish as _pub
    definition = demo_definition(main)
    definition["types"]["patient"]["properties"]["id"]["mask"] = "last4"
    _pub(client, owner, ws, definition)


def test_connections_never_reveal_masked_keys(client, demo):
    owner, _, ws, main, _ = demo
    with SessionLocal() as db:
        from app.services import data_stores
        with data_stores.open_duckdb(db.get(DataSourceRecord, main), write=True) as conn:
            conn.execute("update patients set mrn = 'MRN-77001234' where mrn = 'P-1'")
            conn.execute("update referrals set patient_id = 'MRN-77001234' where patient_id = 'P-1'")
    _mask_patient_key(client, owner, ws, main)
    reads = []
    result = _run(ws, {"action": "connections", "type": "doctor", "key": "D-1",
                       "path": [{"link": "referral_doctor"}, {"link": "referral_patient"}]}, reads=reads)
    assert result["rows"] and "MRN-77001234" not in str(result)
    assert len(reads) >= 3  # the start, the step in between and the end are all field-access reads


def test_search_never_reveals_masked_keys(client, demo):
    owner, _, ws, main, _ = demo
    _mask_patient_key(client, owner, ws, main)
    result = _run(ws, {"action": "search", "type": "patient", "text": "Indore"})
    assert result["rows"] and "P-1" not in str(result)


def test_exact_word_matches_rank_above_meaning_guesses(demo, memory_graph, monkeypatch):
    _, _, ws, _, _ = demo
    monkeypatch.setattr(memory_graph, "similar", lambda *_a, **_k: [("R-1", 0.9), ("R-2", 0.8), ("R-3", 0.1)])
    rows = _run(ws, {"action": "search", "type": "referral", "text": "eye", "limit": 3})["rows"]
    assert rows[0]["id"] == "R-3"  # "routine eye check" has the word; vector guesses come after


def test_part_of_a_word_counts_less_than_a_strong_meaning_match(demo, memory_graph, monkeypatch):
    _, _, ws, _, _ = demo
    monkeypatch.setattr(memory_graph, "similar", lambda *_a, **_k: [("R-3", 0.9), ("R-2", 0.2), ("R-1", 0.1)])
    rows = _run(ws, {"action": "search", "type": "referral", "text": "ang", "limit": 3})["rows"]
    assert rows[0]["id"] == "R-3"  # "ang" is only inside "angina": no whole-word bonus
