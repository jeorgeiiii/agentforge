"""Health records (FHIR R4) block against a fake FHIR server: SMART sign-in, paging, masking, access log, safety."""

import json
import sys
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import activities  # noqa: E402
import fhir_client  # noqa: E402
from activities import execute_node  # noqa: E402

pytestmark = pytest.mark.asyncio
BASE = "https://ehr.example.test/fhir/r4"
TOKEN_URL = "https://ehr.example.test/oauth2/token"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PEM = KEY.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                        serialization.NoEncryption()).decode()

PATIENT = {"resourceType": "Patient", "id": "p1", "birthDate": "1980-11-14", "gender": "female",
           "name": [{"use": "official", "given": ["Jane", "Ann"], "family": "Doe"}],
           "telecom": [{"system": "phone", "value": "312-555-0199"}],
           "identifier": [{"type": {"coding": [{"code": "MR"}]}, "value": "MRN-77"}]}


def observation(i, flag="N"):
    return {"resourceType": "Observation", "id": f"o{i}", "status": "final", "subject": {"reference": "Patient/p1"},
            "code": {"coding": [{"system": "http://loinc.org", "code": "2823-3", "display": "Potassium"}]},
            "valueQuantity": {"value": 4.0 + i / 10, "unit": "mmol/L"}, "issued": f"2026-11-1{i}T08:00:00Z",
            "interpretation": [{"coding": [{"code": flag}]}],
            "referenceRange": [{"low": {"value": 3.5, "unit": "mmol/L"}, "high": {"value": 5.1, "unit": "mmol/L"}}]}


def bundle(resources, next_url=None):
    return {"resourceType": "Bundle", "type": "searchset",
            "entry": [{"resource": r, "search": {"mode": "match"}} for r in resources],
            "link": [{"relation": "next", "url": next_url}] if next_url else []}


@pytest.fixture
def server(monkeypatch):
    state = {"key": {"base_url": BASE, "auth": "smart_backend", "client_id": "agentforge-app", "token_url": TOKEN_URL,
                     "private_key": PEM, "key_id": "k1", "scope": "system/Observation.read system/Patient.read"},
             "requests": [], "logs": [], "token_calls": 0, "pages": {}}

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        state["requests"].append(request)
        if url == TOKEN_URL:
            state["token_calls"] += 1
            form = parse_qs(request.content.decode())
            claims = jwt.decode(form["client_assertion"][0], KEY.public_key(), algorithms=["RS384"], audience=TOKEN_URL)
            assert claims["iss"] == claims["sub"] == "agentforge-app" and form["grant_type"] == ["client_credentials"]
            assert jwt.get_unverified_header(form["client_assertion"][0])["kid"] == "k1"
            return httpx.Response(200, json={"access_token": "tok-1", "expires_in": 300})
        assert request.headers["authorization"] == "Bearer tok-1" and request.method == "GET"
        if url in state["pages"]:
            return httpx.Response(200, json=state["pages"][url])
        if url.startswith(f"{BASE}/Patient/missing"):
            return httpx.Response(404, json={"resourceType": "OperationOutcome",
                                             "issue": [{"severity": "error", "diagnostics": "Patient/missing not found"}]})
        if url.startswith(f"{BASE}/Patient/p1"):
            return httpx.Response(200, json=PATIENT)
        if url.startswith(f"{BASE}/Observation?"):
            return httpx.Response(200, json=bundle([observation(1), observation(2, "HH")], f"{BASE}/page2"))
        if url == f"{BASE}/metadata":
            return httpx.Response(200, json={"resourceType": "CapabilityStatement", "fhirVersion": "4.0.1",
                                             "software": {"name": "Test EHR"},
                                             "rest": [{"resource": [{"type": "Patient"}, {"type": "Observation"}]}]})
        return httpx.Response(503, text="down")

    async def fake_api(method, path, json=None, timeout=10):
        if path.startswith("/internal/credentials/"):
            return {"type": "custom", "data": state["key"]}
        if path.startswith("/internal/access-log"):
            state["logs"].append(json)
            return {"ok": True}
        raise AssertionError(path)

    async def public_ok(url):
        return None

    fhir_client._tokens.clear()
    monkeypatch.setattr(fhir_client, "TRANSPORT", httpx.MockTransport(handler))
    monkeypatch.setattr(activities.api_client, "call", fake_api)
    monkeypatch.setattr(activities, "validate_public_http_url", public_ok)
    return state


def _run(config):
    return execute_node({"node": {"id": "f", "type": "fhir", "config": {"credential_id": 9, **config}},
                         "input": None, "run_input": {}, "run": {"workflow_id": "wf-fhir"}})


async def test_search_signs_in_pages_and_flattens(server):
    server["pages"][f"{BASE}/page2"] = bundle([observation(3)])
    out = (await _run({"action": "search", "resource_type": "Observation",
                       "params": {"patient": "p1", "category": "laboratory"}}))["outputs"]["main"]
    assert out["count"] == 3 and out["more_available"] is False and server["token_calls"] == 1  # token reused
    row = out["rows"][1]
    assert {k: row[k] for k in ("patient", "test_name", "test_code", "value", "unit", "flag", "reference_range")} == {
        "patient": "p1", "test_name": "Potassium", "test_code": "2823-3", "value": 4.2, "unit": "mmol/L",
        "flag": "HH", "reference_range": "3.5-5.1 mmol/L"}
    first = str(server["requests"][1].url)
    assert "patient=p1" in first and "category=laboratory" in first and "_count=" in first
    [log] = server["logs"]
    assert log["record_ids"] == ["p1"] and log["rows"] == 3 and "value" in log["columns"]
    assert "Potassium" not in json.dumps(log)  # ids and column names only


async def test_limit_stops_paging_and_says_more_is_available(server):
    out = (await _run({"action": "search", "resource_type": "Observation", "max_results": 2}))["outputs"]["main"]
    assert out["count"] == 2 and out["more_available"] is True


async def test_masking_from_the_server_key(server):
    server["key"]["masking"] = {"name": "initials", "date_of_birth": "year", "phone": "last4"}
    out = (await _run({"action": "read", "resource_type": "Patient", "id": "p1", "include_raw": True}))["outputs"]["main"]
    row = out["rows"][0]
    assert (row["name"], row["date_of_birth"], row["phone"], row["mrn"]) == ("J.A.D.", 1980, "••••0199", "MRN-77")
    assert "resources" not in out and "masks fields" in out["warnings"][0]  # raw FHIR would leak the real name


async def test_a_next_page_on_another_server_is_refused(server):
    server["pages"][f"{BASE}/page2"] = bundle([], "https://evil.example/steal")
    server["pages"]["https://evil.example/steal"] = bundle([observation(9)])
    with pytest.raises(Exception, match="another server"):
        await _run({"action": "search", "resource_type": "Observation", "params": {"patient": "p1"}})


async def test_clear_errors_and_retry_rules(server):
    with pytest.raises(Exception, match="Patient/missing not found"):
        await _run({"action": "read", "resource_type": "Patient", "id": "missing"})
    with pytest.raises(Exception, match="not a FHIR resource type"):
        await _run({"action": "search", "resource_type": "patients; DROP"})
    with pytest.raises(fhir_client.FhirError, match="503"):  # server down -> retryable error type
        await _run({"action": "search", "resource_type": "Encounter"})
    server["key"]["base_url"] = "http://ehr.example.test/fhir"
    with pytest.raises(Exception, match="https"):
        await _run({"action": "capabilities"})


async def test_capabilities_as_a_connection_test(server):
    out = (await _run({"action": "capabilities"}))["outputs"]["main"]
    assert out["resources"] == ["Observation", "Patient"] and "FHIR 4.0.1" in out["text"]


async def test_bearer_token_servers_work_too(server):
    server["key"] = {"base_url": BASE, "auth": "bearer", "token": "tok-1"}
    out = (await _run({"action": "read", "resource_type": "Patient", "id": "p1"}))["outputs"]["main"]
    assert out["rows"][0]["name"] == "Jane Ann Doe" and server["token_calls"] == 0
