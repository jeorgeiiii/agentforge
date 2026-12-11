"""Consent list: raw contacts never stored, checks per channel/purpose, workflow STOP replies, workspace isolation."""

from app.db import SessionLocal
from app.models import ContactPreferenceRecord, GraphRecord, RunRecord
from tests.test_api import _headers, _signup

INTERNAL = {"X-Internal-Token": "test-internal-token"}


def _workspace(client, email, workflow_id):
    owner = _signup(client, email)
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    with SessionLocal() as db:
        graph = GraphRecord(name="Reminders", definition={"nodes": [], "edges": []}, workspace_id=ws)
        db.add(graph)
        db.flush()
        db.add(RunRecord(graph_id=graph.id, workflow_id=workflow_id, status="running", input={}))
        db.commit()
    return owner, ws


def _check(client, workflow_id, contacts, channel, purpose="service", mode="opt_out_only"):
    return client.post(f"/internal/consent/check?workflow_id={workflow_id}", headers=INTERNAL, json={
        "contacts": contacts, "channel": channel, "purpose": purpose, "mode": mode}).json()["answers"]


def test_opt_outs_by_hand_and_by_reply_and_raw_contacts_are_never_stored(client):
    owner, ws = _workspace(client, "desk@consent.test", "wf-consent-1")
    added = client.post(f"/workspaces/{ws}/contact-preferences", headers=_headers(owner),
                        json={"contact": "+91 98765 43210", "status": "opted_out", "channel": "sms"})
    assert added.status_code == 201 and added.json()["contact"] == "••••3210"
    saved = client.post("/internal/consent/record?workflow_id=wf-consent-1", headers=INTERNAL, json={"entries": [
        {"contact": "Mei@Shop.test", "status": "opted_out", "channel": "email", "source": "replied STOP"}]})
    assert saved.status_code == 200
    answers = _check(client, "wf-consent-1", ["098765-43210", "mei@shop.test", "ravi@shop.test", ""], "sms")
    assert [a["allowed"] for a in answers] == [False, True, True, False]  # mei opted out of EMAIL only
    assert "no usable" in answers[3]["reason"]
    assert _check(client, "wf-consent-1", ["mei@shop.test"], "email")[0]["allowed"] is False
    with SessionLocal() as db:
        stored = " ".join(f"{r.contact_hash} {r.contact_hint}" for r in db.query(ContactPreferenceRecord).all())
    assert "9876543210" not in stored and "mei@shop.test" not in stored


def test_marketing_needs_consent_and_lists_stay_in_their_workspace(client):
    owner, ws = _workspace(client, "marketing@consent.test", "wf-consent-2")
    _workspace(client, "other@consent-elsewhere.test", "wf-consent-3")
    client.post(f"/workspaces/{ws}/contact-preferences", headers=_headers(owner),
                json={"contact": "asha@x.test", "status": "consented", "purpose": "marketing"})
    answers = _check(client, "wf-consent-2", ["asha@x.test", "ravi@x.test"], "email", "marketing", "require_consent")
    assert [a["allowed"] for a in answers] == [True, False]
    other = _check(client, "wf-consent-3", ["asha@x.test"], "email", "marketing", "require_consent")
    assert other[0]["allowed"] is False  # another workspace's consent does not count
    listed = client.get(f"/workspaces/{ws}/contact-preferences?contact=ASHA@x.test", headers=_headers(owner)).json()
    assert [e["status"] for e in listed] == ["consented"]


def test_packs_list_templates_and_concepts(client):
    packs = {p["id"]: p for p in client.get("/packs").json()}
    assert {"finance", "healthcare"} <= set(packs)
    assert "patient_outreach" in [t["id"] for t in packs["healthcare"]["templates"]]
