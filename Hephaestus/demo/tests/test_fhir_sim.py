"""The synthetic EHR speaks enough FHIR R4 for the Health records block, read-only, plus a demo 'new lab' door."""

import json
from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient

from demo.fhir_sim.app import create_app
from demo.medical_office.data import generate

TODAY = date(2026, 11, 17)


@pytest.fixture()
def bundle_path(tmp_path):
    path = tmp_path / "bundle.json"
    path.write_text(json.dumps(generate(today=TODAY).fhir_bundle))
    return path


@pytest.fixture()
def client(bundle_path):
    return TestClient(create_app(bundle_path, admin_token="admin-secret", read_token="read-secret"),
                      base_url="http://fhir.local", headers={"Authorization": "Bearer read-secret"})


def test_metadata_and_read(client):
    meta = client.get("/fhir/metadata").json()
    assert meta["resourceType"] == "CapabilityStatement" and meta["fhirVersion"].startswith("4.")
    assert {"Patient", "Observation"} <= {r["type"] for r in meta["rest"][0]["resource"]}
    assert client.get("/fhir/Patient/pt-001").json()["name"][0]["family"] == "Sharma"
    missing = client.get("/fhir/Patient/nope")
    assert missing.status_code == 404 and missing.json()["resourceType"] == "OperationOutcome"


def test_needs_the_read_token(bundle_path):
    anonymous = TestClient(create_app(bundle_path, admin_token="a", read_token="r"), base_url="http://fhir.local")
    assert anonymous.get("/fhir/Patient/pt-001").status_code == 401


def test_search_filters_sort_and_paging(client):
    body = client.get("/fhir/Observation", params={"patient": "pt-001", "code": "http://loinc.org|2823-3",
                                                   "_sort": "-date", "_count": "2"}).json()
    assert body["type"] == "searchset" and body["total"] == 3
    assert [e["resource"]["valueQuantity"]["value"] for e in body["entry"]] == [5.9, 4.8]
    [next_link] = [link["url"] for link in body["link"] if link["relation"] == "next"]
    assert next_link.startswith("http://fhir.local/fhir/Observation?")
    rest = client.get(next_link).json()
    assert [e["resource"]["valueQuantity"]["value"] for e in rest["entry"]] == [4.6]
    assert not [link for link in rest["link"] if link["relation"] == "next"]
    since = client.get("/fhir/Observation", params={"subject": "Patient/pt-001", "date": f"ge{TODAY}"}).json()
    assert [e["resource"]["valueQuantity"]["value"] for e in since["entry"]] == [5.9]


def test_everything_and_read_only(client):
    everything = client.get("/fhir/Patient/pt-001/$everything").json()
    kinds = {e["resource"]["resourceType"] for e in everything["entry"]}
    assert {"Patient", "Condition", "MedicationRequest", "Observation", "ServiceRequest"} <= kinds
    assert all(e["resource"]["resourceType"] == "Patient" or e["resource"]["subject"]["reference"] == "Patient/pt-001"
               for e in everything["entry"])
    assert client.post("/fhir/Patient", json={}).status_code == 405
    assert client.delete("/fhir/Patient/pt-001").status_code == 405


def test_deliver_a_new_lab_needs_the_admin_token(client):
    new = {"patient": "pt-002", "loinc": "4548-4", "value": 8.1}
    assert client.post("/_demo/deliver", json=new).status_code == 401
    made = client.post("/_demo/deliver", json=new, headers={"Authorization": "Bearer admin-secret"})
    assert made.status_code == 201
    obs = client.get(f"/fhir/Observation/{made.json()['id']}").json()
    assert obs["valueQuantity"] == {"value": 8.1, "unit": "%"}
    assert obs["interpretation"][0]["coding"][0]["code"] == "H"


@pytest.mark.asyncio
async def test_the_worker_fhir_client_reads_it(bundle_path):
    import fhir_client
    from agentforge_core.fhir import flatten

    async def ok(_url):
        return None

    app = create_app(bundle_path, admin_token="a", read_token="read-secret")
    client = fhir_client.FhirClient({"base_url": "http://fhir.local/fhir", "auth": "bearer", "token": "read-secret"},
                                    "sim", ok, transport=httpx.ASGITransport(app=app), allow_http=True)
    resources, more = await client.search("Observation", [("patient", "pt-001"), ("code", "2823-3")], 2)
    assert more is True and len(resources) == 2
    rows = [flatten(r) for r in resources]
    assert {"test_name", "value", "unit", "flag"} <= set(rows[0])
    assert rows[0]["test_name"] == "Potassium"
