"""Synthetic practice for the Medical Office demo: a FHIR R4 bundle (the "EHR") plus practice-operations tables.

Everything here is invented. Dates are relative to `today` so the story is always "this week": Asha Sharma's new
potassium of 5.9 arrived this morning, her cardiology referral has been waiting 21 days, and her message about a
refill and chest tightness is still unanswered. Cases are kept textbook-simple (no clinician has reviewed them).
"""

from __future__ import annotations

import csv
import json
import random
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any

TABLES = ("patients", "calendar_blocks", "appointments", "messages", "referrals", "care_items", "lab_followups",
          "briefings", "encounter_drafts")
PHYSICIAN = "Dr. Neha Rao"

# name, birth date, sex, phone, conditions, medications, sms opt-out
PEOPLE = [
    ("Asha Sharma", "1961-03-12", "female", "555-0101", ["ckd3", "htn"], ["Lisinopril 20 mg once daily"], False),
    ("Ravi Kumar", "1968-07-24", "male", "555-0102", ["t2dm"], ["Metformin 1000 mg twice daily"], False),
    ("Maria Gomez", "1975-06-02", "female", "555-0103", ["htn"], ["Amlodipine 5 mg once daily"], False),
    ("Maria Fernandes", "1990-09-21", "female", "555-0104", [], [], True),
    ("John Miller", "1954-01-30", "male", "555-0105", ["htn", "hld"], ["Atorvastatin 40 mg once daily"], False),
    ("Priya Nair", "1983-11-05", "female", "555-0106", ["asthma"], ["Albuterol inhaler as needed"], False),
    ("David Chen", "1972-04-18", "male", "555-0107", ["hld"], ["Atorvastatin 20 mg once daily"], False),
    ("Fatima Khan", "1959-08-09", "female", "555-0108", ["t2dm", "htn"], ["Metformin 500 mg twice daily"], False),
    ("Robert Brown", "1948-12-01", "male", "555-0109", ["htn"], ["Losartan 50 mg once daily"], True),
    ("Meera Iyer", "1995-02-14", "female", "555-0110", [], [], False),
    ("Samuel Okafor", "1966-10-27", "male", "555-0111", ["hld"], ["Rosuvastatin 10 mg once daily"], False),
    ("Linda Park", "1979-05-03", "female", "555-0112", ["htn"], ["Hydrochlorothiazide 25 mg once daily"], False),
]
CONDITIONS = {
    "ckd3": ("433144002", "Chronic kidney disease stage 3"),
    "htn": ("59621000", "Essential hypertension"),
    "t2dm": ("44054006", "Type 2 diabetes mellitus"),
    "hld": ("55822004", "Hyperlipidemia"),
    "asthma": ("195967001", "Asthma"),
}
# LOINC code, display, unit, low, high
LABS = {
    "potassium": ("2823-3", "Potassium", "mmol/L", 3.5, 5.1),
    "creatinine": ("2160-0", "Creatinine", "mg/dL", 0.6, 1.2),
    "egfr": ("62238-1", "eGFR (CKD-EPI)", "mL/min/1.73m2", 60, None),
    "hba1c": ("4548-4", "Hemoglobin A1c", "%", None, 5.7),
    "ldl": ("13457-7", "LDL cholesterol", "mg/dL", None, 100),
}


@dataclass
class Practice:
    fhir_bundle: dict[str, Any]
    tables: dict[str, list[dict[str, Any]]]


def _stamp(day: date, hour: int, minute: int = 0) -> str:
    return datetime.combine(day, time(hour, minute), tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def _local(day: date, hour: int, minute: int = 0) -> str:
    return datetime.combine(day, time(hour, minute)).isoformat(timespec="minutes")


def _flag(value: float, low, high) -> str:
    if low is not None and value < low:
        return "L"
    if high is not None and value > high:
        return "H"
    return "N"


def _observation(oid: str, fid: str, lab: str, value: float, when: str) -> dict[str, Any]:
    code, display, unit, low, high = LABS[lab]
    reference = {}
    if low is not None:
        reference["low"] = {"value": low, "unit": unit}
    if high is not None:
        reference["high"] = {"value": high, "unit": unit}
    return {"resourceType": "Observation", "id": oid, "status": "final",
            "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/observation-category",
                                      "code": "laboratory"}]}],
            "code": {"coding": [{"system": "http://loinc.org", "code": code, "display": display}], "text": display},
            "subject": {"reference": f"Patient/{fid}"}, "effectiveDateTime": when, "issued": when,
            "valueQuantity": {"value": value, "unit": unit},
            "interpretation": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation",
                                            "code": _flag(value, low, high)}]}],
            "referenceRange": [reference]}


def generate(seed: int = 7, today: date | None = None) -> Practice:
    today = today or date.today()
    rng = random.Random(seed)
    entries: list[dict[str, Any]] = []
    tables: dict[str, list[dict[str, Any]]] = {name: [] for name in TABLES}
    ids: dict[str, tuple[str, str]] = {}  # name -> (patient_id, fhir_id)
    obs_n = 0

    def add(resource):
        entries.append({"fullUrl": f"urn:uuid:{resource['resourceType']}-{resource['id']}", "resource": resource})

    def obs(fid, lab, value, day, hour=8, minute=0):
        nonlocal obs_n
        obs_n += 1
        resource = _observation(f"obs-{obs_n:04d}", fid, lab, value, _stamp(day, hour, minute))
        add(resource)
        return resource

    for n, (name, born, sex, phone, conditions, meds, opted_out) in enumerate(PEOPLE, start=1):
        pid, fid = f"P{n:03d}", f"pt-{n:03d}"
        ids[name] = (pid, fid)
        given, family = name.split(" ", 1)
        add({"resourceType": "Patient", "id": fid, "birthDate": born, "gender": sex,
             "name": [{"use": "official", "given": [given], "family": family}],
             "telecom": [{"system": "phone", "value": phone}],
             "identifier": [{"type": {"coding": [{"code": "MR"}]}, "value": f"MRN-{1000 + n}"}],
             "meta": {"tag": [{"code": "SYNTHETIC", "display": "Synthetic demo data"}]}})
        tables["patients"].append({"patient_id": pid, "fhir_id": fid, "mrn": f"MRN-{1000 + n}", "name": name,
                                   "birth_date": born, "sex": sex, "phone": phone,
                                   "preferred_contact": "sms" if not opted_out else "phone",
                                   "sms_opt_out": opted_out, "physician": PHYSICIAN})
        for c, key in enumerate(conditions, start=1):
            code, display = CONDITIONS[key]
            add({"resourceType": "Condition", "id": f"cond-{n:03d}-{c}", "subject": {"reference": f"Patient/{fid}"},
                 "clinicalStatus": {"coding": [{"code": "active"}]},
                 "code": {"coding": [{"system": "http://snomed.info/sct", "code": code, "display": display}],
                          "text": display},
                 "onsetDateTime": f"{2015 + c + n % 5}-01-15"})
        for m, text in enumerate(meds, start=1):
            add({"resourceType": "MedicationRequest", "id": f"med-{n:03d}-{m}", "status": "active",
                 "intent": "order", "subject": {"reference": f"Patient/{fid}"},
                 "medicationCodeableConcept": {"text": text}, "authoredOn": str(today - timedelta(days=200)),
                 "dosageInstruction": [{"text": text.split(" ", 2)[-1]}]})
        # routine labs for everyone except the story values set below
        if name not in ("Asha Sharma", "Ravi Kumar"):
            day = today - timedelta(days=rng.randint(20, 160))
            obs(fid, "potassium", round(rng.uniform(3.8, 4.9), 1), day)
            obs(fid, "creatinine", round(rng.uniform(0.7, 1.1), 2), day)
            if "t2dm" in conditions:
                obs(fid, "hba1c", round(rng.uniform(6.4, 7.2), 1), day)
            if "hld" in conditions:
                obs(fid, "ldl", rng.randint(80, 130), day)

    # --- Asha Sharma: CKD 3 + HTN on lisinopril; potassium rising; eGFR falling; new result this morning.
    pid, fid = ids["Asha Sharma"]
    obs(fid, "potassium", 4.6, today - timedelta(days=180))
    obs(fid, "egfr", 52, today - timedelta(days=180))
    obs(fid, "potassium", 4.8, today - timedelta(days=90))
    obs(fid, "egfr", 48, today - timedelta(days=90))
    obs(fid, "creatinine", 1.3, today - timedelta(days=90))
    newest_k = obs(fid, "potassium", 5.9, today, hour=0, minute=40)
    add({"resourceType": "ServiceRequest", "id": "sr-asha-cardio", "status": "active", "intent": "order",
         "subject": {"reference": f"Patient/{fid}"}, "authoredOn": str(today - timedelta(days=21)),
         "code": {"coding": [{"system": "http://snomed.info/sct", "code": "306206005",
                              "display": "Referral to cardiology service"}], "text": "Referral to cardiology"},
         "reasonCode": [{"text": "Exertional chest discomfort; hypertension"}]})
    tables["referrals"].append({"referral_id": "R-001", "patient_id": pid, "specialty": "Cardiology",
                                "reason": "Exertional chest discomfort; hypertension",
                                "sent_on": str(today - timedelta(days=21)), "status": "sent", "appointment_on": "",
                                "last_contact_on": str(today - timedelta(days=21)), "fhir_id": "sr-asha-cardio"})
    tables["messages"].append({"message_id": "M-001", "patient_id": pid, "received_at": _local(today, 7, 52),
                               "channel": "portal", "direction": "in",
                               "body": "Hi, can I get my lisinopril refilled? I'm almost out. Also I've had some "
                                       "chest tightness since last evening when I climb stairs.",
                               "category": "", "urgency": "", "status": "new", "handled_by": ""})

    # --- Ravi Kumar: type 2 diabetes; HbA1c ordered 30 days ago, never drawn.
    pid, fid = ids["Ravi Kumar"]
    obs(fid, "hba1c", 7.4, today - timedelta(days=200))
    obs(fid, "potassium", 4.3, today - timedelta(days=200))
    add({"resourceType": "ServiceRequest", "id": "sr-ravi-a1c", "status": "active", "intent": "order",
         "subject": {"reference": f"Patient/{fid}"}, "authoredOn": str(today - timedelta(days=30)),
         "code": {"coding": [{"system": "http://loinc.org", "code": "4548-4", "display": "Hemoglobin A1c"}],
                  "text": "Hemoglobin A1c"}})
    tables["care_items"].append({"item_id": "C-001", "patient_id": pid, "kind": "lab",
                                 "description": "HbA1c (ordered, not yet drawn)",
                                 "due_on": str(today - timedelta(days=16)), "status": "overdue"})

    # --- Other operations rows, so every table has data.
    for name, kind, description, days, status in (
            ("Fatima Khan", "screening", "Diabetic eye exam", 40, "overdue"),
            ("Robert Brown", "screening", "Colorectal cancer screening", 20, "overdue"),  # opted out of SMS
            ("John Miller", "vaccine", "Influenza vaccine", -10, "due"),
            ("Linda Park", "lab", "Lipid panel", -30, "due"),
            ("David Chen", "lab", "Lipid panel", 120, "done")):
        tables["care_items"].append({"item_id": f"C-{len(tables['care_items']) + 1:03d}", "patient_id": ids[name][0],
                                     "kind": kind, "description": description,
                                     "due_on": str(today - timedelta(days=days)), "status": status})
    for name, specialty, reason, days, status, appt in (
            ("John Miller", "Ophthalmology", "Routine eye exam", 30, "scheduled", 5),
            ("Fatima Khan", "Endocrinology", "Diabetes review", 60, "completed", -20)):
        tables["referrals"].append({"referral_id": f"R-{len(tables['referrals']) + 1:03d}", "patient_id": ids[name][0],
                                    "specialty": specialty, "reason": reason,
                                    "sent_on": str(today - timedelta(days=days)), "status": status,
                                    "appointment_on": str(today + timedelta(days=appt)),
                                    "last_contact_on": str(today - timedelta(days=7)), "fhir_id": ""})
    for name, hour, body, category, status in (
            ("Maria Gomez", 9, "Can I move my appointment to next week?", "scheduling", "answered"),
            ("Priya Nair", 11, "What time does the office open on Saturday?", "admin", "answered")):
        tables["messages"].append({"message_id": f"M-{len(tables['messages']) + 1:03d}", "patient_id": ids[name][0],
                                   "received_at": _local(today - timedelta(days=1), hour), "channel": "portal",
                                   "direction": "in", "body": body, "category": category, "urgency": "routine",
                                   "status": status, "handled_by": "Front desk"})

    # Physician calendar: ED shifts Tue/Thu 07:00-19:00; clinic Mon/Wed/Fri 09:00-17:00 - this week and next.
    monday = today - timedelta(days=today.weekday())
    for offset in range(14):
        day = monday + timedelta(days=offset)
        if day.weekday() in (1, 3):
            kind, start, end = "ed_shift", 7, 19
        elif day.weekday() in (0, 2, 4):
            kind, start, end = "clinic", 9, 17
        else:
            continue
        tables["calendar_blocks"].append({"block_id": f"B-{offset:02d}", "physician": PHYSICIAN, "kind": kind,
                                          "starts_at": _local(day, start), "ends_at": _local(day, end)})
    clinic_days = [monday + timedelta(days=o) for o in range(14) if (monday + timedelta(days=o)).weekday() in (0, 2, 4)]
    for n, name in enumerate(("Maria Gomez", "Linda Park", "David Chen", "Samuel Okafor", "Meera Iyer")):
        day = clinic_days[n % len(clinic_days)]
        tables["appointments"].append({"appointment_id": f"A-{n + 1:03d}", "patient_id": ids[name][0],
                                       "starts_at": _local(day, 9 + n), "ends_at": _local(day, 9 + n, 30),
                                       "kind": "follow-up", "status": "booked", "reason": "Routine follow-up"})

    # Closed-loop history: an older, fully closed result (so the Labs page shows what "done" looks like).
    fid = ids["John Miller"][1]
    old = obs(fid, "ldl", 162, today - timedelta(days=45))
    tables["lab_followups"].append({"followup_id": "L-001", "patient_id": ids["John Miller"][0],
                                    "observation_id": old["id"], "test": "LDL cholesterol", "value": "162 mg/dL",
                                    "flag": "H", "status": "closed", "task_id": "",
                                    "acknowledged_at": _local(today - timedelta(days=44), 10),
                                    "decision": "Increase atorvastatin to 40 mg; repeat lipids in 3 months",
                                    "notified_at": _local(today - timedelta(days=44), 15)})
    tables["briefings"].append({"briefing_id": "BR-000", "date": str(today - timedelta(days=1)),
                                "text": "Yesterday: 2 messages answered by the front desk; no urgent results.",
                                "created_at": _local(today - timedelta(days=1), 6, 30)})
    tables["encounter_drafts"].append({"draft_id": "D-000", "patient_id": ids["Linda Park"][0],
                                       "created_at": _local(today - timedelta(days=3), 14),
                                       "source": "visit", "subjective": "Feels well; no headaches.",
                                       "objective": "BP 128/80.", "assessment": "Hypertension, controlled.",
                                       "plan": "Continue hydrochlorothiazide; recheck in 6 months.",
                                       "status": "final"})
    assert newest_k["subject"]["reference"] == f"Patient/{ids['Asha Sharma'][1]}"
    bundle = {"resourceType": "Bundle", "type": "collection",
              "meta": {"tag": [{"code": "SYNTHETIC", "display": "Synthetic demo data"}]}, "entry": entries}
    return Practice(fhir_bundle=bundle, tables=tables)


def write(practice: Practice, out_dir: Path) -> None:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "fhir_bundle.json").write_text(json.dumps(practice.fhir_bundle, indent=1), encoding="utf-8")
    for name, rows in practice.tables.items():
        with open(out_dir / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Write the synthetic practice (FHIR bundle + CSVs).")
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    write(generate(args.seed), args.out_dir)
    print(f"Wrote synthetic practice to {args.out_dir}")
