"""FHIR helpers: input checks, server settings, flattening (known and unknown record types), bundles."""

import pytest

from agentforge_core.builtin_nodes import register_builtin_nodes, validate_agent_config
from agentforge_core.fhir import (bundle_resources, check_id, check_params, check_resource_type,
                                  check_server_settings, flatten, next_link, outcome_message)
from agentforge_core.registry import validate_node_config


def test_inputs_are_checked_before_anything_is_sent():
    assert check_resource_type("Observation") == "Observation"
    assert check_id("abc-12.3") == "abc-12.3"
    assert check_params({"code": ["2823-3", "2951-2"], "date": "ge2026-11-01"}) == [
        ("code", "2823-3"), ("code", "2951-2"), ("date", "ge2026-11-01")]
    for bad in (lambda: check_resource_type("Patient/../x"), lambda: check_id("1 OR 1=1"),
                lambda: check_params({"x y": "1"}), lambda: check_params({"name": "a\r\nInjected: 1"})):
        with pytest.raises(ValueError):
            bad()


def test_server_settings_explain_what_is_missing():
    assert check_server_settings({"base_url": "https://ehr.test/r4", "auth": "none"}) == []
    problems = " ".join(check_server_settings({"base_url": "http://ehr.test", "auth": "smart_backend", "alg": "HS256"}))
    for word in ("https://", "client_id", "token_url", "private_key", "RS384"):
        assert word in problems


def test_unknown_record_types_still_become_rows():
    row = flatten({"resourceType": "Immunization", "id": "i1", "status": "completed",
                   "occurrenceDateTime": "2026-01-02", "patient": {"reference": "Patient/p9"}, "vaccineCode": {}})
    assert row == {"resource_type": "Immunization", "id": "i1", "status": "completed",
                   "occurrenceDateTime": "2026-01-02", "patient": "p9"}


def test_condition_and_appointment_rows():
    condition = flatten({"resourceType": "Condition", "id": "c1", "subject": {"reference": "Patient/p1"},
                         "code": {"text": "Type 2 diabetes", "coding": [{"code": "E11.9"}]},
                         "clinicalStatus": {"coding": [{"code": "active"}]}, "onsetDateTime": "2019-04-01"})
    assert (condition["description"], condition["code"], condition["status"]) == ("Type 2 diabetes", "E11.9", "active")
    visit = flatten({"resourceType": "Appointment", "id": "a1", "status": "booked", "start": "2026-11-16T09:00:00Z",
                     "participant": [{"actor": {"reference": "Patient/p1"}}, {"actor": {"reference": "Practitioner/d7"}}]})
    assert (visit["patient"], visit["clinician"]) == ("p1", "d7")


def test_bundles_paging_and_server_errors():
    page = {"resourceType": "Bundle", "entry": [{"resource": {"id": "1"}}, {"resource": {"resourceType": "OperationOutcome"},
                                                                          "search": {"mode": "outcome"}}],
            "link": [{"relation": "self", "url": "a"}, {"relation": "next", "url": "b"}]}
    assert bundle_resources(page) == [{"id": "1"}] and next_link(page) == "b"
    assert outcome_message({"resourceType": "OperationOutcome", "issue": [{"diagnostics": "bad date"}]}) == "bad date"


def test_block_and_agent_tool_settings():
    register_builtin_nodes()
    assert validate_node_config("fhir", {"credential_id": 1, "action": "read", "resource_type": "Patient"})  # no id
    assert validate_node_config("fhir", {"credential_id": 1, "action": "search", "resource_type": "Observation",
                                         "params": {"patient": "{{ $json.id }}"}}) == []
    tool = {"name": "ehr", "node": {"type": "fhir", "config": {"credential_id": 3}}}
    assert validate_agent_config({"tools": [tool]}) == []


def test_results_without_a_lab_flag_are_still_compared_with_their_range():
    def obs(value, low=3.5, high=5.1):
        return flatten({"resourceType": "Observation", "id": "o", "valueQuantity": {"value": value, "unit": "mmol/L"},
                        "referenceRange": [{"low": {"value": low}, "high": {"value": high}}]})
    assert [obs(6.2)["range_check"], obs(3.1)["range_check"], obs(4.0)["range_check"]] == ["high", "low", "normal"]
    assert obs(6.2)["flag"] is None  # the lab's own flag is never invented
    no_range = flatten({"resourceType": "Observation", "id": "o", "valueString": "positive"})
    assert no_range["range_check"] is None
