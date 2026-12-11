"""Sensitive-data guard: workflows touching sensitive data may only use AI keys covered by a data agreement."""

import json

import pytest

from app.db import SessionLocal
from app.models import CredentialRecord, DataSourceRecord, GraphRecord, WorkspaceRecord
from app.services.common import ServiceError
from app.services.credentials import encrypt_value
from app.services.data_sources import validate_dictionary
from app.services.sensitive import check_sensitive_data


def _setup(db, sensitive: bool):
    ws = WorkspaceRecord(name="Clinic")
    db.add(ws)
    db.flush()
    source = DataSourceRecord(workspace_id=ws.id, name="Clinic EHR export", kind="sqlite", encrypted_url="x",
                              dictionary={"sensitive_data": sensitive})
    plain = CredentialRecord(workspace_id=ws.id, name="Groq", type="api_key",
                             encrypted_data=encrypt_value(json.dumps({"api_key": "k"})))
    covered = CredentialRecord(workspace_id=ws.id, name="Azure (data agreement)", type="api_key",
                               encrypted_data=encrypt_value(json.dumps({"api_key": "k", "provider": "azure_openai",
                                                                        "data_agreement": True})))
    graph = GraphRecord(name="Labs", definition={}, workspace_id=ws.id)
    db.add_all([source, plain, covered, graph])
    db.commit()
    return graph, source, plain, covered


def _ir(source_id, credential_id):
    """An agent with a database tool nested inside it - the guard must see both."""
    return {"nodes": {"agent": {"id": "agent", "label": "Lab coordinator", "type": "agent", "config": {
        "model": "m", "credential_id": credential_id,
        "tools": [{"id": "db", "type": "database", "config": {"data_source_id": source_id, "action": "query"}}]}}}}


def test_sensitive_workflow_with_an_uncovered_ai_key_is_refused(client):
    with SessionLocal() as db:
        graph, source, plain, _ = _setup(db, sensitive=True)
        with pytest.raises(ServiceError) as error:
            check_sensitive_data(db, graph, _ir(source.id, plain.id))
        assert error.value.status_code == 422
        assert "Lab coordinator" in str(error.value) and "data-protection agreement" in str(error.value)


def test_sensitive_workflow_with_a_covered_key_runs(client):
    with SessionLocal() as db:
        graph, source, _, covered = _setup(db, sensitive=True)
        check_sensitive_data(db, graph, _ir(source.id, covered.id))


def test_ordinary_data_is_unaffected(client):
    with SessionLocal() as db:
        graph, source, plain, _ = _setup(db, sensitive=False)
        check_sensitive_data(db, graph, _ir(source.id, plain.id))


@pytest.mark.parametrize("dictionary, refused", [
    ({"masking": {"email": "hide"}}, True),                              # masked columns: sensitive by default
    ({"masking": {"email": "hide"}, "sensitive_data": False}, False),    # explicit opt-out (synthetic test data)
    ({"masking": {}}, False),                                            # nothing masked, nothing marked
    ({}, False),
])
def test_a_database_that_masks_columns_is_sensitive_by_default(client, dictionary, refused):
    with SessionLocal() as db:
        graph, source, plain, covered = _setup(db, sensitive=False)
        source.dictionary = dictionary
        db.commit()
        if refused:
            with pytest.raises(ServiceError):
                check_sensitive_data(db, graph, _ir(source.id, plain.id))
            check_sensitive_data(db, graph, _ir(source.id, covered.id))   # a covered key still runs
        else:
            check_sensitive_data(db, graph, _ir(source.id, plain.id))


def test_dictionary_accepts_timezone_and_sensitive_flag():
    cleaned, _ = validate_dictionary({"timezone": "America/New_York", "sensitive_data": True}, None)
    assert cleaned["timezone"] == "America/New_York" and cleaned["sensitive_data"] is True
    for bad in ({"timezone": "Mars/Base"}, {"sensitive_data": "yes"}):
        with pytest.raises(ServiceError):
            validate_dictionary(bad, None)


def test_a_document_marked_sensitive_also_needs_a_covered_key(client):
    with SessionLocal() as db:
        graph, _, plain, covered = _setup(db, sensitive=False)
        ir = {"nodes": {"fax": {"id": "fax", "label": "Read referral fax", "type": "read_document",
                                "config": {"file": 3, "sensitive_data": True, "model": "m", "credential_id": plain.id}}}}
        with pytest.raises(ServiceError, match="Read referral fax"):
            check_sensitive_data(db, graph, ir)
        ir["nodes"]["fax"]["config"]["credential_id"] = covered.id
        check_sensitive_data(db, graph, ir)


def test_health_records_blocks_count_as_sensitive_by_nature(client):
    with SessionLocal() as db:
        graph, _, plain, covered = _setup(db, sensitive=False)
        ir = {"nodes": {"agent": {"id": "agent", "label": "Results agent", "type": "agent", "config": {
            "model": "m", "credential_id": plain.id,
            "tools": [{"name": "ehr", "node": {"type": "fhir", "config": {"credential_id": 77}}}]}}}}
        with pytest.raises(ServiceError, match="Results agent"):
            check_sensitive_data(db, graph, ir)
        ir["nodes"]["agent"]["config"]["credential_id"] = covered.id
        check_sensitive_data(db, graph, ir)


def test_outside_reads_are_written_to_the_audit_log(client):
    from app.models import AuditEventRecord, RunRecord

    with SessionLocal() as db:
        graph, *_ = _setup(db, sensitive=False)
        db.add(RunRecord(graph_id=graph.id, workflow_id="wf-access-1", status="running", input={}))
        db.commit()
        workspace = graph.workspace_id
    headers = {"X-Internal-Token": "test-internal-token"}
    body = {"source": "FHIR ehr.test", "action": "search", "what": "Observation", "record_ids": ["p1"], "rows": 3,
            "secret_values": "must not be stored"}
    assert client.post("/internal/access-log?workflow_id=wf-access-1", headers=headers, json=body).status_code == 200
    assert client.post("/internal/access-log?workflow_id=nope", headers=headers, json=body).status_code == 403
    with SessionLocal() as db:
        [event] = db.query(AuditEventRecord).filter_by(workspace_id=workspace, action="data.external_read").all()
        assert event.details["record_ids"] == ["p1"] and "secret_values" not in event.details


def _fhir_key(db, ws_id, synthetic, base_url="http://127.0.0.1:8090/fhir"):
    key = CredentialRecord(workspace_id=ws_id, name="Synthetic EHR", type="custom",
                           encrypted_data=encrypt_value(json.dumps({"base_url": base_url,
                                                                    "auth": "bearer", "token": "t",
                                                                    **({"synthetic_data": True} if synthetic else {})})))
    db.add(key)
    db.commit()
    return key


def _fhir_ir(ai_key, fhir_key):
    return {"nodes": {"agent": {"id": "agent", "label": "Records analyst", "type": "agent", "config": {
        "model": "m", "credential_id": ai_key,
        "tools": [{"name": "ehr", "node": {"type": "fhir", "config": {"credential_id": fhir_key}}}]}}}}


@pytest.mark.parametrize("synthetic, dev_switch, app_env, allowed", [
    (True, True, "development", True),    # a local demo over a synthetic EHR
    (True, False, "development", False),  # the mark alone does nothing
    (False, True, "development", False),  # a real EHR is sensitive even on a laptop
    (True, True, "production", False),   # never in production
])
def test_a_synthetic_ehr_key_counts_only_in_local_development(client, monkeypatch, synthetic, dev_switch, app_env,
                                                             allowed):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "fhir_allow_private_hosts", dev_switch)
    monkeypatch.setattr(get_settings(), "app_env", app_env)
    with SessionLocal() as db:
        graph, _, plain, _ = _setup(db, sensitive=False)
        ir = _fhir_ir(plain.id, _fhir_key(db, graph.workspace_id, synthetic).id)
        if allowed:
            check_sensitive_data(db, graph, ir)
        else:
            with pytest.raises(ServiceError, match="Records analyst"):
                check_sensitive_data(db, graph, ir)


@pytest.mark.parametrize("base_url, app_env, allowed", [
    ("https://ehr.realhospital.example/fhir/r4", "development", False),  # a real EHR marked synthetic: still sensitive
    ("http://fhir.local/fhir", "development", True),                    # listed in FHIR_DEV_HOSTS
    ("http://127.0.0.1:8090/fhir", "staging", False),                    # only development or test
])
def test_the_synthetic_mark_counts_only_for_local_demo_hosts(client, monkeypatch, base_url, app_env, allowed):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "fhir_allow_private_hosts", True)
    monkeypatch.setattr(get_settings(), "fhir_dev_hosts", "fhir.local")
    monkeypatch.setattr(get_settings(), "app_env", app_env)
    with SessionLocal() as db:
        graph, _, plain, _ = _setup(db, sensitive=False)
        ir = _fhir_ir(plain.id, _fhir_key(db, graph.workspace_id, True, base_url).id)
        if allowed:
            check_sensitive_data(db, graph, ir)
        else:
            with pytest.raises(ServiceError, match="Records analyst"):
                check_sensitive_data(db, graph, ir)


def test_business_objects_with_private_properties_follow_the_database_mark(client):
    """Private properties make an object type sensitive - unless every database behind it is explicitly marked
    "sensitive_data": false (synthetic/test data), the same rule as a direct database read."""
    from app.services.sensitive import _sensitive_object_types

    with SessionLocal() as db:
        graph, source, plain, _ = _setup(db, sensitive=False)
        ws = graph.workspace_id
        definition = {"types": {"patient": {"label": "Patient", "key": "id", "properties": {
            "id": {"type": "id"}, "email": {"type": "text", "sensitive": True, "mask": "hide"}},
            "mappings": [{"data_source_id": source.id, "table": "patients", "columns": {"id": "id", "email": "email"}}]}},
            "links": []}
        import app.services.ontology as onto
        record = onto.ensure_for_workspace(db, ws)
        from app.models import OntologyVersionRecord
        db.add(OntologyVersionRecord(ontology_id=record.id, version=99, definition=definition))
        record.published_version = 99
        source.dictionary = {"sensitive_data": False}                      # owner: synthetic test data
        db.commit()
        assert _sensitive_object_types(db, ws, ["patient"]) == set()
        source.dictionary = {}                                             # not marked: private props count
        db.commit()
        assert _sensitive_object_types(db, ws, ["patient"]) == {"'patient'"}


def test_a_key_for_an_approved_private_model_counts_as_covered(client, monkeypatch):
    """A model on the company's own servers (PRIVATE_MODEL_URLS, set by the admin) keeps the data in-house."""
    from app.config import get_settings
    from app.services.sensitive import credential_has_agreement

    monkeypatch.setattr(get_settings(), "private_model_urls", "http://ollama:11434/v1")
    with SessionLocal() as db:
        graph, source, _, _ = _setup(db, sensitive=True)
        local = CredentialRecord(workspace_id=graph.workspace_id, name="Ollama", type="api_key",
                                 encrypted_data=encrypt_value(json.dumps({"api_key": "x", "base_url": "http://ollama:11434/v1"})))
        other = CredentialRecord(workspace_id=graph.workspace_id, name="Somewhere", type="api_key",
                                 encrypted_data=encrypt_value(json.dumps({"api_key": "x", "base_url": "http://ollama:9999/v1"})))
        db.add_all([local, other])
        db.commit()
        assert credential_has_agreement(db, local.id) is True
        assert credential_has_agreement(db, other.id) is False
        check_sensitive_data(db, graph, _ir(source.id, local.id))            # sensitive data may go to it
        with pytest.raises(ServiceError):
            check_sensitive_data(db, graph, _ir(source.id, other.id))
