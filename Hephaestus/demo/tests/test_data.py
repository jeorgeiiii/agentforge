"""The synthetic practice: the story the demo tells must always be true in the generated data."""

import csv
from datetime import date, datetime, timedelta

from demo.medical_office.data import TABLES, generate, write

TODAY = date(2026, 11, 17)  # a Tuesday


def _p():
    return generate(seed=7, today=TODAY)


def _resources(practice, kind):
    return [e["resource"] for e in practice.fhir_bundle["entry"] if e["resource"]["resourceType"] == kind]


def _obs(practice, patient_id, loinc):
    rows = [o for o in _resources(practice, "Observation")
            if o["subject"]["reference"] == f"Patient/{patient_id}" and o["code"]["coding"][0]["code"] == loinc]
    return sorted(rows, key=lambda o: o["effectiveDateTime"])


def _patient(practice, name):
    [row] = [r for r in practice.tables["patients"] if r["name"] == name]
    return row


def test_twelve_patients_in_both_halves():
    p = _p()
    assert p.fhir_bundle["resourceType"] == "Bundle" and p.fhir_bundle["type"] == "collection"
    assert len(_resources(p, "Patient")) == 12 and len(p.tables["patients"]) == 12
    fhir_ids = {r["id"] for r in _resources(p, "Patient")}
    assert {r["fhir_id"] for r in p.tables["patients"]} == fhir_ids
    assert set(p.tables) == set(TABLES)


def test_asha_story():
    p = _p()
    asha = _patient(p, "Asha Sharma")
    fid = asha["fhir_id"]
    conditions = {c["code"]["coding"][0]["display"] for c in _resources(p, "Condition")
                  if c["subject"]["reference"] == f"Patient/{fid}"}
    assert {"Chronic kidney disease stage 3", "Essential hypertension"} <= conditions
    meds = [m["medicationCodeableConcept"]["text"] for m in _resources(p, "MedicationRequest")
            if m["subject"]["reference"] == f"Patient/{fid}"]
    assert any(m.startswith("Lisinopril") for m in meds)
    potassium = _obs(p, fid, "2823-3")
    assert [o["valueQuantity"]["value"] for o in potassium] == [4.6, 4.8, 5.9]
    newest = datetime.fromisoformat(potassium[-1]["effectiveDateTime"].replace("Z", "+00:00"))
    assert newest.date() == TODAY
    assert potassium[-1]["interpretation"][0]["coding"][0]["code"] == "H"
    assert not [f for f in p.tables["lab_followups"] if f["observation_id"] == potassium[-1]["id"]]
    assert [o["valueQuantity"]["value"] for o in _obs(p, fid, "62238-1")] == [52, 48]
    [referral] = [r for r in p.tables["referrals"] if r["patient_id"] == asha["patient_id"]]
    assert referral["specialty"] == "Cardiology" and referral["status"] == "sent" and not referral["appointment_on"]
    assert date.fromisoformat(referral["sent_on"]) == TODAY - timedelta(days=21)
    [message] = [m for m in p.tables["messages"] if m["patient_id"] == asha["patient_id"] and m["status"] == "new"]
    assert "refill" in message["body"].lower() and "chest tightness" in message["body"].lower()


def test_ravi_overdue_hba1c():
    p = _p()
    ravi = _patient(p, "Ravi Kumar")
    orders = [s for s in _resources(p, "ServiceRequest")
              if s["subject"]["reference"] == f"Patient/{ravi['fhir_id']}" and s["code"]["coding"][0]["code"] == "4548-4"]
    assert [date.fromisoformat(o["authoredOn"]) for o in orders] == [TODAY - timedelta(days=30)]
    results_since = [o for o in _obs(p, ravi["fhir_id"], "4548-4")
                     if o["effectiveDateTime"][:10] >= orders[0]["authoredOn"]]
    assert results_since == []
    assert [c for c in p.tables["care_items"] if c["patient_id"] == ravi["patient_id"] and c["status"] == "overdue"]


def test_two_marias_and_ed_shifts():
    p = _p()
    assert len([r for r in p.tables["patients"] if r["name"].startswith("Maria ")]) == 2
    shifts = [b for b in p.tables["calendar_blocks"] if b["kind"] == "ed_shift"]
    assert shifts
    for block in shifts:
        start, end = datetime.fromisoformat(block["starts_at"]), datetime.fromisoformat(block["ends_at"])
        assert start.strftime("%a %H:%M") in {"Tue 07:00", "Thu 07:00"} and end.strftime("%H:%M") == "19:00"
    assert any(datetime.fromisoformat(b["starts_at"]).date() == TODAY for b in shifts)


def test_every_observation_is_complete():
    for o in _resources(_p(), "Observation"):
        assert o["code"]["coding"][0]["code"] and o["code"]["coding"][0]["display"]
        assert o["valueQuantity"]["value"] is not None and o["valueQuantity"]["unit"]
        assert o["effectiveDateTime"] and o["referenceRange"]


def test_stable_for_the_same_seed_and_csvs_round_trip(tmp_path):
    a, b = _p(), _p()
    assert a.fhir_bundle == b.fhir_bundle and a.tables == b.tables
    write(a, tmp_path)
    assert (tmp_path / "fhir_bundle.json").is_file()
    for name in TABLES:
        with open(tmp_path / f"{name}.csv", newline="") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == len(a.tables[name]) and rows, name


def test_an_opted_out_patient_has_an_overdue_item():
    p = _p()
    robert = _patient(p, "Robert Brown")
    assert robert["sms_opt_out"] is True
    assert [c for c in p.tables["care_items"] if c["patient_id"] == robert["patient_id"] and c["status"] == "overdue"]
