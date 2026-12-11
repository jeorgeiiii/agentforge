"""Set up the hospital/clinic use case in a LOCAL AgentForge (Branc-1, API on :8001) - synthetic data only.

Connects the synthetic clinic database (tests/generate_clinic.py), adds its data dictionary, saves the Groq key from
.env as an AI key, and creates four workflows:
  1. Ask the clinic (AI)              - type any question about the clinic data
  2. Lab results follow-up (no AI)    - unreviewed critical/abnormal results -> one task each
  3. Daily clinical briefing (AI)     - today's schedule, urgent results, unfinished work
  4. Lab results coordinator (AI)     - finds result problems and creates tasks itself
Reads the test account from test-accounts.local.md and URLs from .env.branc1.local; prints no secrets.
"""

import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "core"))
from agentforge_core.role_templates import CLINICAL_SAFETY, COMMON_METHOD, DAILY_BRIEFING, LAB_TRACKING, PACKS, pack_concepts  # noqa: E402

API = "http://127.0.0.1:8001"
local = dict(line.split("=", 1) for line in (ROOT / ".env.branc1.local").read_text().splitlines() if "=" in line)
groq_key = re.search(r"^GROQ_API_KEY=(.+)$", (ROOT / ".env").read_text(encoding="utf-8"), re.M).group(1).strip().strip('"')
account = (ROOT / "test-accounts.local.md").read_text(encoding="utf-8").split("## Branc-1 local test account")[-1]
EMAIL, PASSWORD = re.search(r"email: (\S+)", account).group(1), re.search(r"password: (\S+)", account).group(1)
MODEL, BASE_URL = "openai/gpt-oss-120b", "https://api.groq.com/openai/v1"


def call(method, path, body=None, token=None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path} -> {e.code}: {e.read()[:400]!r}")


token = call("POST", "/auth/login", {"email": EMAIL, "password": PASSWORD})["token"]
ws = call("GET", "/workspaces", token=token)[0]["id"]

source = call("POST", f"/workspaces/{ws}/data-sources", {
    "name": "Riverbend clinic (synthetic test data)", "url": local["CLINIC_READ_URL"], "max_rows": 200,
    "description": "Fictional family practice: patients, appointments, visits, lab orders and results, problems, "
                   "medications, referrals, practice settings. Synthetic test data - no real patients."}, token)
dictionary = json.loads((ROOT / "tests" / "clinic_dictionary.json").read_text())
# Synthetic data and a Groq key (no data agreement): not marked sensitive here. With REAL patient data set
# "sensitive_data": true and use an AI key with a data agreement (HIPAA BAA) - AgentForge then enforces it.
saved = call("PATCH", f"/data-sources/{source['id']}", {"dictionary": dictionary}, token)
print("database connected:", saved["table_count"], "tables; dictionary warnings:", saved["dictionary_warnings"] or "none")

cred = call("POST", "/credentials", {"name": "Groq (testing)", "type": "api_key", "workspace_id": ws,
                                     "data": {"api_key": groq_key, "base_url": BASE_URL}}, token)
CONCEPTS = pack_concepts("healthcare")


def db_tools(source_id):
    def tool(name, action, description):
        config = {"data_source_id": source_id, "action": action}
        if action in ("list_tables", "describe_table"):
            config["concepts"] = CONCEPTS
        return {"name": name, "description": description, "node": {"type": "database", "config": config}}
    return [tool("list_tables", "list_tables", "FIRST call: the clinic's data dictionary - today's date, policies, "
                 "which tables/columns hold patients, appointments, labs, referrals."),
            tool("describe_table", "describe_table", "Columns of one table."),
            tool("query", "query", "Run ONE read-only SQL SELECT on the clinic database (PostgreSQL).")]


def agent(prompt, system, tools, steps=14):
    return {"model": MODEL, "base_url": BASE_URL, "credential_id": cred["id"], "prompt": prompt, "system": system,
            "tools": tools, "max_steps": steps, "temperature": 0.1, "max_tokens": 2000,
            "context_budget_tokens": 7000, "max_tool_result_chars": 4000}


def workflow(name, description, middle, edges=None):
    nodes = [{"id": "start", "type": "start", "label": "Start", "config": {}}, *middle,
             {"id": "end", "type": "end", "label": "End", "config": {}}]
    ids = [n["id"] for n in nodes]
    return call("POST", "/graphs", {"name": name, "description": description, "workspace_id": ws, "definition": {
        "nodes": nodes, "edges": edges or [{"source": a, "target": b} for a, b in zip(ids, ids[1:])],
        "positions": {i: {"x": 260 * k, "y": 120} for k, i in enumerate(ids)}}}, token)


ASK_SYSTEM = ("You answer questions from clinic staff about the practice's records.\n\n" + COMMON_METHOD + "\n\n"
              + CLINICAL_SAFETY + "\n\nAnswer in plain English for non-technical staff: a one-line answer first, then "
              "the details as a short list or table, then what you checked. Cite record ids.")
created = [workflow("Ask the clinic (AI)", "Type any question about patients, appointments, lab results or referrals.",
                    [{"id": "ask", "type": "agent", "label": "Clinic data assistant",
                      "config": agent("{{ $input.question }}", ASK_SYSTEM, db_tools(source["id"]))}])]

LAB_SQL = """SELECT r.res_id, r.pt_id, r.test_desc, r.result_val, r.units, r.abn_flag, r.resulted_ts::date AS resulted_on,
  p.prov_name AS clinician,
  CASE WHEN r.abn_flag IN ('HH','LL') THEN 'urgent' ELSE 'high' END AS priority,
  CASE WHEN r.abn_flag IN ('HH','LL') THEN 'Critical result' WHEN r.abn_flag IN ('H','L') THEN 'Abnormal result'
       ELSE 'Out of range (lab sent no flag)' END AS problem
FROM lab_res r JOIN lab_ord o ON o.ord_id = r.ord_id JOIN providers p ON p.prov_id = o.ordering_prov
WHERE r.reviewed_by IS NULL
  AND (r.abn_flag IN ('H','L','HH','LL') OR r.result_val > r.ref_high OR r.result_val < r.ref_low)
ORDER BY priority DESC, r.resulted_ts"""
created.append(workflow("Lab results follow-up (no AI)",
                        "Finds unreviewed critical/abnormal results and creates one task per result. No AI needed.",
                        [{"id": "find", "type": "database", "label": "Find unreviewed abnormal results",
                          "config": {"data_source_id": source["id"], "action": "query", "sql": LAB_SQL}},
                         {"id": "tasks", "type": "create_task", "label": "Create a task per result",
                          "config": {"rows": "{{ $json.rows }}", "title": "{problem}: {test_desc} {result_val} {units} (patient {pt_id})",
                                     "details": "Resulted {resulted_on}. Lab flag: {abn_flag}. Clinician to review.",
                                     "assignee": "{clinician}", "priority_field": "priority",
                                     "dedupe_key": "lab_result:{res_id}", "due_in_days": 0}}]))

created.append(workflow("Daily clinical briefing (AI)", "Today's schedule, urgent results and unfinished work.",
                        [{"id": "brief", "type": "agent", "label": "Daily briefing",
                          "config": agent("Prepare today's briefing for the practice.", DAILY_BRIEFING["instructions"],
                                          db_tools(source["id"]), steps=16)}]))

task_tool = {"name": "create_task", "node": {"type": "create_task", "config": {}}}
created.append(workflow("Lab results coordinator (AI)", "Finds every lab result problem and creates follow-up tasks.",
                        [{"id": "labs", "type": "agent", "label": "Lab results coordinator",
                          "config": agent("Check all lab results and orders now and create follow-up tasks.",
                                          LAB_TRACKING["instructions"], db_tools(source["id"]) + [task_tool], steps=18)}]))

for g in created:
    print(f"workflow {g['id']}: {g['name']}")
print("healthcare pack roles:", PACKS["healthcare"]["templates"])
