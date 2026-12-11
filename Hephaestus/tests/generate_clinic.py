"""Synthetic clinic database for testing the healthcare pack - FICTIONAL people and practice, no real data.

"Riverbend Family Medicine" (US, America/Chicago). Table/column names are EHR-export style on purpose
(pt_demographics, sched_appt, lab_res ...) - not AgentForge's concept names - so the data dictionary has to do its job.
Today in this data = 2026-11-13.

Writes: tests/clinic_db.sql, tests/clinic_dictionary.json, tests/clinic_answer_key.json
Run:    python tests/generate_clinic.py
"""

import datetime as dt
import json
import random
from pathlib import Path

random.seed(7)
HERE = Path(__file__).parent
TODAY = dt.date(2026, 11, 13)

FIRST = ["Jane", "Omar", "Mei", "Carlos", "Aisha", "Liam", "Grace", "Ravi", "Sofia", "Ethan", "Priya", "Noah", "Hana",
         "Lucas", "Zara", "Diego", "Amara", "Owen", "Leah", "Mateo", "Nora", "Isaac", "Yuki", "Samuel", "Ivy", "Felix",
         "Rosa", "Kofi", "Elena", "Theo"]
LAST = ["Doe", "Haddad", "Lin", "Ruiz", "Khan", "Walsh", "Okafor", "Patel", "Rossi", "Brooks", "Nair", "Fischer",
        "Sato", "Silva", "Ahmed", "Torres", "Mensah", "Clarke", "Levy", "Garcia", "Berg", "Cohen", "Tanaka", "Adeyemi",
        "Novak", "Weber", "Moreno", "Boateng", "Petrov", "Hughes"]
PROVIDERS = [(1, "Dr. Alan Reyes", "MD"), (2, "Dr. Priya Shah", "MD"), (3, "Kim Morgan", "NP")]
TESTS = {  # code: (name, unit, low, high)
    "2823-3": ("Potassium", "mmol/L", 3.5, 5.1), "2345-7": ("Glucose", "mg/dL", 70, 99),
    "4548-4": ("HbA1c", "%", 4.0, 5.6), "718-7": ("Hemoglobin", "g/dL", 12.0, 17.5),
    "2160-0": ("Creatinine", "mg/dL", 0.6, 1.3), "2093-3": ("Cholesterol", "mg/dL", 0, 199),
    "3016-3": ("TSH", "mIU/L", 0.4, 4.0),
}


def d(days):  # date relative to today
    return (TODAY + dt.timedelta(days=days)).isoformat()


def ts(days, hour=9, minute=0):
    return f"{d(days)} {hour:02d}:{minute:02d}:00"


def q(v):
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


rows = {t: [] for t in ["providers", "pt_demographics", "sched_appt", "visits", "lab_ord", "lab_res", "prob_list",
                        "med_list", "referrals", "practice_settings"]}
key = {"critical_unreviewed": [], "abnormal_unreviewed": [], "abnormal_no_flag": [], "overdue_orders": [],
       "stat_overdue": [], "no_follow_up": [], "orphan_result": [], "duplicate_pending": [],
       "referral_no_appt": [], "referral_no_report": [], "report_unreviewed": [], "unsigned_notes": [],
       "todays_appointments": 0, "no_shows_yesterday": []}

for pid, (provider_id, name, cred) in enumerate(PROVIDERS, 1):
    rows["providers"].append({"prov_id": provider_id, "prov_name": name, "credential": cred})

for i in range(30):
    pid = 1001 + i
    born = dt.date(1940 + random.randint(0, 65), random.randint(1, 12), random.randint(1, 28))
    rows["pt_demographics"].append({
        "pt_id": pid, "mrn": f"RB{pid:06d}", "first_nm": FIRST[i], "last_nm": LAST[i], "dob": born.isoformat(),
        "sex": random.choice(["F", "M"]), "phone": f"(312) 555-{1000 + i:04d}",
        "email": f"{FIRST[i].lower()}.{LAST[i].lower()}@example.test", "pcp_id": PROVIDERS[i % 3][0]})

rows["practice_settings"] += [
    {"setting": "lab_turnaround_days", "value": "7"}, {"setting": "stat_turnaround_hours", "value": "24"},
    {"setting": "abnormal_follow_up_days", "value": "30"}, {"setting": "referral_appointment_days", "value": "14"},
    {"setting": "referral_report_days", "value": "10"}, {"setting": "reminder_days_before", "value": "2"}]

# ---- problems & meds (some)
for pid, problem, code, meds in [(1001, "Type 2 diabetes", "E11.9", ["Metformin 500 mg twice daily"]),
                                 (1002, "Hypertension", "I10", ["Lisinopril 10 mg daily"]),
                                 (1004, "Chronic kidney disease stage 3", "N18.3", ["Losartan 50 mg daily"]),
                                 (1007, "Hypothyroidism", "E03.9", ["Levothyroxine 75 mcg daily"]),
                                 (1012, "Hyperlipidemia", "E78.5", ["Atorvastatin 20 mg nightly"]),
                                 (1015, "Type 2 diabetes", "E11.9", ["Insulin glargine 20 units nightly"])]:
    rows["prob_list"].append({"pt_id": pid, "dx_desc": problem, "icd10": code, "dx_status": "active", "onset": d(-900)})
    for m in meds:
        rows["med_list"].append({"pt_id": pid, "med_name": m.split(" ")[0], "sig": m, "med_status": "active", "start_dt": d(-700)})

# ---- labs: orders + results
order_id, result_id = 5000, 9000


def order(pid, code, days_ago, priority="routine", prov=None):
    global order_id
    order_id += 1
    rows["lab_ord"].append({"ord_id": order_id, "pt_id": pid, "ordering_prov": prov or PROVIDERS[(pid - 1001) % 3][0],
                            "loinc": code, "test_desc": TESTS[code][0], "ordered_ts": ts(-days_ago, 10),
                            "priority": priority, "ord_status": "active"})
    return order_id


def result(oid, pid, code, value, flag, days_ago, reviewed_by=None):
    global result_id
    result_id += 1
    name, unit, low, high = TESTS[code]
    rows["lab_res"].append({"res_id": result_id, "ord_id": oid, "pt_id": pid, "loinc": code, "test_desc": name,
                            "result_val": value, "units": unit, "ref_low": low, "ref_high": high, "abn_flag": flag,
                            "resulted_ts": ts(-days_ago, 14), "reviewed_by": reviewed_by,
                            "reviewed_ts": ts(-days_ago + 1, 9) if reviewed_by else None})
    return result_id


# normal, reviewed history
for pid in range(1001, 1031):
    for code in random.sample(list(TESTS), 2):
        name, unit, low, high = TESTS[code]
        oid = order(pid, code, random.randint(40, 200))
        result(oid, pid, code, round(random.uniform(low + (high - low) * .2, high - (high - low) * .2), 1), "N",
               random.randint(35, 195), reviewed_by=PROVIDERS[(pid - 1001) % 3][0])

# planted: critical, unreviewed
for pid, code, val, flag in [(1004, "2823-3", 6.4, "HH"), (1015, "2345-7", 42, "LL")]:
    rid = result(order(pid, code, 2), pid, code, val, flag, 1)
    key["critical_unreviewed"].append(rid)
# planted: abnormal, unreviewed
for pid, code, val, flag in [(1001, "4548-4", 8.4, "H"), (1007, "3016-3", 7.9, "H"), (1020, "718-7", 10.1, "L")]:
    rid = result(order(pid, code, 4), pid, code, val, flag, 3)
    key["abnormal_unreviewed"].append(rid)
# planted: outside range but the lab sent NO flag
rid = result(order(1012, "2093-3", 5), 1012, "2093-3", 262, None, 4)
key["abnormal_no_flag"].append(rid)
# planted: orders without results, past turnaround (7 days) + one STAT past 24 h
for pid, code, days in [(1002, "2160-0", 12), (1009, "718-7", 9)]:
    key["overdue_orders"].append(order(pid, code, days))
key["stat_overdue"].append(order(1018, "2823-3", 2, priority="stat"))
order(1025, "2345-7", 3)  # pending but within turnaround - must NOT be flagged
# planted: duplicate pending order (same patient + test, both open)
first = order(1022, "4548-4", 5)
second = order(1022, "4548-4", 1)
key["duplicate_pending"] += [first, second]
# planted: abnormal, reviewed 40 days ago, no visit since (follow-up window 30 days)
rid = result(order(1016, "2160-0", 42), 1016, "2160-0", 2.1, "H", 41, reviewed_by=2)
key["no_follow_up"].append(rid)
# planted: result with no matching order
result_id += 1
rows["lab_res"].append({"res_id": result_id, "ord_id": 99999, "pt_id": 1030, "loinc": "718-7", "test_desc": "Hemoglobin",
                        "result_val": 13.2, "units": "g/dL", "ref_low": 12.0, "ref_high": 17.5, "abn_flag": "N",
                        "resulted_ts": ts(-2, 11), "reviewed_by": None, "reviewed_ts": None})
key["orphan_result"].append(result_id)

# ---- appointments: today, yesterday (one no-show), upcoming
appt = 7000
for slot, pid in enumerate([1001, 1004, 1007, 1012, 1015, 1019, 1023, 1027]):
    appt += 1
    rows["sched_appt"].append({"appt_id": appt, "pt_id": pid, "prov_id": PROVIDERS[slot % 2][0],
                               "appt_start": ts(0, 9 + slot // 2, 30 * (slot % 2)), "appt_len_min": 30,
                               "appt_type": random.choice(["Follow-up", "Annual physical", "Diabetes review"]),
                               "appt_status": "booked"})
    key["todays_appointments"] += 1
for pid, status in [(1002, "completed"), (1008, "no-show"), (1011, "completed"), (1014, "cancelled")]:
    appt += 1
    rows["sched_appt"].append({"appt_id": appt, "pt_id": pid, "prov_id": 1, "appt_start": ts(-1, 10), "appt_len_min": 30,
                               "appt_type": "Follow-up", "appt_status": status})
    if status == "no-show":
        key["no_shows_yesterday"].append(appt)
for pid in [1003, 1006]:
    appt += 1
    rows["sched_appt"].append({"appt_id": appt, "pt_id": pid, "prov_id": 2, "appt_start": ts(2, 11), "appt_len_min": 30,
                               "appt_type": "Follow-up", "appt_status": "booked"})

# ---- visits (encounters) incl. unsigned notes
enc = 3000
for pid, days, signed in [(1002, 1, True), (1011, 1, True), (1005, 6, False), (1013, 3, False), (1001, 60, True),
                          (1016, 80, True)]:
    enc += 1
    rows["visits"].append({"enc_id": enc, "pt_id": pid, "prov_id": 1, "enc_dt": d(-days), "reason": "Follow-up visit",
                           "note_status": "signed" if signed else "open"})
    if not signed:
        key["unsigned_notes"].append(enc)

# ---- referrals
for ref_id, pid, to, days_sent, status, report_dt, reviewed, bucket in [
        (601, 1004, "Nephrology - Lakeside Kidney Center", 20, "sent", None, None, "referral_no_appt"),
        (602, 1007, "Endocrinology - North Shore Clinic", 25, "seen", None, None, "referral_no_report"),
        (603, 1015, "Ophthalmology - Clear View Eye", 30, "report received", d(-4), None, "report_unreviewed"),
        (604, 1012, "Cardiology - Heartline", 40, "report received", d(-20), "Dr. Alan Reyes", None),
        (605, 1020, "Hematology - City Blood Center", 5, "sent", None, None, None)]:
    rows["referrals"].append({"ref_id": ref_id, "pt_id": pid, "refer_to": to, "ref_sent_dt": d(-days_sent),
                              "ref_status": status, "seen_dt": d(-days_sent + 12) if status != "sent" else None,
                              "report_rcvd_dt": report_dt, "report_reviewed_by": reviewed})
    if bucket:
        key[bucket].append(ref_id)

# ---- SQL
SCHEMA = """
CREATE TABLE providers (prov_id int PRIMARY KEY, prov_name text, credential text);
CREATE TABLE pt_demographics (pt_id int PRIMARY KEY, mrn text, first_nm text, last_nm text, dob date, sex text,
  phone text, email text, pcp_id int REFERENCES providers(prov_id));
CREATE TABLE sched_appt (appt_id int PRIMARY KEY, pt_id int REFERENCES pt_demographics(pt_id), prov_id int,
  appt_start timestamp, appt_len_min int, appt_type text, appt_status text);
CREATE TABLE visits (enc_id int PRIMARY KEY, pt_id int, prov_id int, enc_dt date, reason text, note_status text);
CREATE TABLE lab_ord (ord_id int PRIMARY KEY, pt_id int, ordering_prov int, loinc text, test_desc text,
  ordered_ts timestamp, priority text, ord_status text);
CREATE TABLE lab_res (res_id int PRIMARY KEY, ord_id int, pt_id int, loinc text, test_desc text, result_val numeric,
  units text, ref_low numeric, ref_high numeric, abn_flag text, resulted_ts timestamp, reviewed_by int,
  reviewed_ts timestamp);
CREATE TABLE prob_list (pt_id int, dx_desc text, icd10 text, dx_status text, onset date);
CREATE TABLE med_list (pt_id int, med_name text, sig text, med_status text, start_dt date);
CREATE TABLE referrals (ref_id int PRIMARY KEY, pt_id int, refer_to text, ref_sent_dt date, ref_status text,
  seen_dt date, report_rcvd_dt date, report_reviewed_by text);
CREATE TABLE practice_settings (setting text PRIMARY KEY, value text);
"""
lines = ["-- Riverbend Family Medicine - SYNTHETIC test data (fictional). Generated by tests/generate_clinic.py",
         "DROP SCHEMA public CASCADE; CREATE SCHEMA public;", SCHEMA]
for table, items in rows.items():
    for r in items:
        lines.append(f"INSERT INTO {table} ({', '.join(r)}) VALUES ({', '.join(q(v) for v in r.values())});")
(HERE / "clinic_db.sql").write_text("\n".join(lines) + "\n", encoding="utf-8")

dictionary = {
    "today": TODAY.isoformat(), "timezone": "America/Chicago", "currency": "USD",
    "notes": "Synthetic test clinic. Result flags: N normal, H/L abnormal, HH/LL critical; abn_flag can be empty - "
             "then compare result_val with ref_low/ref_high. A result is unreviewed when reviewed_by is NULL. An order "
             "has no result when no lab_res row has its ord_id. Patient name = first_nm + last_nm.",
    "policies": {"lab_turnaround_days": "7", "stat_turnaround_hours": "24", "abnormal_follow_up_days": "30",
                 "referral_appointment_days": "14", "referral_report_days": "10", "reminder_days_before": "2"},
    "masking": {"first_nm": "initials", "last_nm": "initials", "dob": "age", "phone": "last4", "email": "hide"},
    "concepts": {
        "patient": {"table": "pt_demographics", "columns": {"id": "pt_id", "name": "first_nm", "date_of_birth": "dob",
                                                            "sex": "sex", "phone": "phone", "primary_clinician": "pcp_id"},
                    "notes": "mrn is the chart number; family name in last_nm"},
        "clinician": {"table": "providers", "columns": {"id": "prov_id", "name": "prov_name", "role": "credential"}},
        "appointment": {"table": "sched_appt", "columns": {"id": "appt_id", "patient": "pt_id", "clinician": "prov_id",
                                                           "start": "appt_start", "type": "appt_type", "status": "appt_status"},
                        "notes": "end = appt_start + appt_len_min minutes; statuses: booked, completed, no-show, cancelled"},
        "encounter": {"table": "visits", "columns": {"id": "enc_id", "patient": "pt_id", "clinician": "prov_id",
                                                     "date": "enc_dt", "reason": "reason", "note_status": "note_status"},
                      "notes": "note_status open = note not signed yet"},
        "lab_order": {"table": "lab_ord", "columns": {"id": "ord_id", "patient": "pt_id", "ordered_by": "ordering_prov",
                                                      "test_name": "test_desc", "test_code": "loinc",
                                                      "ordered_at": "ordered_ts", "priority": "priority", "status": "ord_status"}},
        "lab_result": {"table": "lab_res", "columns": {"id": "res_id", "order": "ord_id", "patient": "pt_id",
                                                       "test_name": "test_desc", "value": "result_val", "unit": "units",
                                                       "flag": "abn_flag", "resulted_at": "resulted_ts",
                                                       "reviewed_by": "reviewed_by", "reviewed_at": "reviewed_ts"},
                       "notes": "reference range = ref_low .. ref_high"},
        "problem": {"table": "prob_list", "columns": {"patient": "pt_id", "description": "dx_desc", "code": "icd10",
                                                      "status": "dx_status", "noted_on": "onset"}},
        "medication": {"table": "med_list", "columns": {"patient": "pt_id", "name": "med_name", "dose": "sig",
                                                        "status": "med_status", "start": "start_dt"}},
        "referral": {"table": "referrals", "columns": {"id": "ref_id", "patient": "pt_id", "to": "refer_to",
                                                       "sent_on": "ref_sent_dt", "status": "ref_status",
                                                       "report_received_on": "report_rcvd_dt"},
                     "notes": "seen_dt = patient seen by the specialist; report_reviewed_by NULL = report not reviewed"},
        "policy": {"table": "practice_settings", "columns": {"name": "setting", "value": "value"}},
    },
}
(HERE / "clinic_dictionary.json").write_text(json.dumps(dictionary, indent=2), encoding="utf-8")
(HERE / "clinic_answer_key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
print("rows:", {t: len(r) for t, r in rows.items()})
print("planted:", {k: v for k, v in key.items() if v})
