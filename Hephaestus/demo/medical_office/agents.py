"""The eight agents of the Medical Office demo, as Hephaestus workflow definitions (data, not code).

Every agent's system prompt starts with "[agent:<slug>]" so the stub model used by tests can tell them apart, and
includes the platform's CLINICAL_SAFETY rules. Deterministic blocks do what must never vary (rules, dedupe, records);
the AI does the reading and the writing.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from agentforge_core.role_templates import CLINICAL_SAFETY

PROMPTS = Path(__file__).with_name("prompts")
PHYSICIAN = "Dr. Neha Rao"


def prompt(slug: str) -> str:
    return f"[agent:{slug}] " + (PROMPTS / f"{slug}.md").read_text(encoding="utf-8").strip() + "\n\n" + CLINICAL_SAFETY


def _ai(ids: dict[str, Any]) -> dict[str, Any]:
    return {"model": ids["model"], "base_url": ids["base_url"], "credential_id": ids["model_credential_id"]}


def _agent(ids, slug, user_prompt, tools, *, steps=10, memory=False, json_output=False) -> dict[str, Any]:
    config = {**_ai(ids), "prompt": user_prompt, "system": prompt(slug), "tools": tools, "max_steps": steps,
              "temperature": 0.1, "max_tokens": 1500, "max_tool_result_chars": 6000}
    if memory:
        config["memory"] = {"type": "window", "window": 12, "session_id": "{{ $trigger.session_id }}"}
    if json_output:
        config["json_output"] = True
    return config


def _objects_tool(name: str, description: str, types: list[str]) -> dict[str, Any]:
    return {"name": name, "description": description, "node": {"type": "objects", "config": {"types": types}}}


def _task_tool(assignee: str | None = None) -> dict[str, Any]:
    config = {"assignee": assignee} if assignee else {}
    return {"name": "create_task", "description": "Add a follow-up to the practice's Tasks inbox.",
            "node": {"type": "create_task", "config": config}}


def _graph(nodes: list[dict[str, Any]], edges: list[tuple] | None = None) -> dict[str, Any]:
    """Nodes in order; edges default to a straight line. An edge (a, b, "true") leaves an IF by that output."""
    ids = [n["id"] for n in nodes]
    pairs = edges or list(zip(ids, ids[1:]))
    return {"nodes": nodes, "edges": [{"source": e[0], "target": e[1], **({"source_handle": e[2]} if len(e) > 2 else {})}
                                      for e in pairs],
            "positions": {i: {"x": 240 * k, "y": 140} for k, i in enumerate(ids)}}


def _node(node_id: str, kind: str, label: str, config: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"id": node_id, "type": kind, "label": label, "config": config or {}}


TRIAGE = [
    {"name": "urgent_symptom", "description": "any possibly urgent symptom (chest pain or tightness, breathing "
                                              "trouble, fainting, sudden weakness, severe bleeding), even if the "
                                              "message is mostly about something else", "route_to": PHYSICIAN},
    {"name": "refill", "description": "medicine refill or prescription request", "route_to": PHYSICIAN},
    {"name": "clinical_question", "description": "a question about health, results or treatment", "route_to": PHYSICIAN},
    {"name": "scheduling", "description": "book, move or cancel a visit", "route_to": "Front desk"},
    {"name": "admin", "description": "billing, forms, hours, anything else", "route_to": "Front desk"},
]


def receptionist(ids: dict[str, Any]) -> dict[str, Any]:
    log_row = {"message_id": "M-C{{ $run.id }}", "patient_id": "", "received_at": "{{ $now }}", "channel": "chat",
               "direction": "in", "body": "{{ $trigger.message }}", "category": '{{ $node["triage"].json.category }}',
               "urgency": '{{ "urgent" if $node["triage"].json.category == "urgent_symptom" else "routine" }}',
               "status": "new", "handled_by": "Receptionist (AI)"}
    return {"name": "Receptionist", "description": "Patient line (chat): identifies the patient, escalates anything "
                                                   "urgent to the physician first, routes the rest. Synthetic data.",
            "definition": _graph([
                _node("chat", "chat_trigger", "Patient message"),
                _node("triage", "classify", "Triage the message", {
                    **_ai(ids), "text": "{{ $trigger.message }}", "categories": TRIAGE, "allow_other": True,
                    "instructions": "If any part of the message could be urgent, choose urgent_symptom."}),
                _node("log", "update_records", "Log the message", {
                    "data_source_id": ids["store_id"], "action": "apply", "operation": "insert",
                    "table": "messages", "rows": [log_row]}),
                _node("is_urgent", "if", "Possibly urgent?", {
                    "condition": '{{ $node["triage"].json.category == "urgent_symptom" }}'}),
                _node("urgent", "create_task", "Urgent: flag for the physician", {
                    # not left to the AI: an urgent-looking message always reaches the physician, identified or not
                    "title": "URGENT: possible urgent symptom in a patient message (chat)",
                    "details": "Patient's own words: {{ $trigger.message }}\nIdentity not yet confirmed by the "
                               "Receptionist - see the chat log.",
                    "priority": "urgent", "assignee": PHYSICIAN, "dedupe_key": "urgent-chat:{{ $run.id }}"}),
                _node("reception", "agent", "Receptionist", _agent(
                    ids, "receptionist",
                    'Patient message: {{ $trigger.message }}\nTriage: {{ $node["triage"].json.text }}',
                    [_objects_tool("find_patient", "Find the patient (by name; then check date of birth).",
                                   ["patient", "appointment"]),
                     _task_tool()], memory=True)),
                _node("end", "end", "Reply"),
            ], edges=[("chat", "triage"), ("triage", "log"), ("log", "is_urgent"), ("is_urgent", "urgent", "true"),
                      ("urgent", "reception"), ("is_urgent", "reception", "false"), ("reception", "end")])}


def _fhir(ids: dict[str, Any], **config: Any) -> dict[str, Any]:
    return {"credential_id": ids["fhir_credential_id"], **config}


def records_analyst(ids: dict[str, Any]) -> dict[str, Any]:
    return {"name": "Medical Records Analyst", "description": "Prepare me for this patient: everything in the EHR, "
                                                             "summarised with a source for every statement.",
            "definition": _graph([
                _node("start", "start", "Which patient"),
                _node("patient", "objects", "The patient", {
                    "types": ["patient"], "request": {"action": "get", "type": "patient",
                                                      "key": "{{ $input.patient_id }}"}}),
                _node("ehr", "fhir", "Everything in the EHR", _fhir(
                    ids, action="patient_everything", id='{{ $node["patient"].json.rows[0].fhir_id }}',
                    max_results=200)),
                _node("summary", "summarise", "Pre-visit summary", {
                    **_ai(ids), "records": '{{ $node["ehr"].json.rows }}', "id_field": "id", "max_statements": 10,
                    "focus": "A pre-visit brief for Dr. Neha Rao: active problems, current medicines, the latest "
                             "results with their trend (oldest to newest, with dates), and open orders or referrals.",
                    "instructions": "Facts first. Trends only as inferences, with the values they rest on. "
                                    "No treatment suggestions."}),
                _node("end", "end", "Summary"),
            ])}


LAB_RULES = [
    {"name": "Potassium critically high (demo rule)", "severity": "critical",
     "conditions": [{"field": "test_code", "op": "equals", "value": "2823-3"}, {"field": "value", "op": "gt", "value": 6.0}],
     "message": "Potassium above 6.0 mmol/L - demo rule, not clinically validated"},
    {"name": "Potassium high (demo rule)", "severity": "high",
     "conditions": [{"field": "test_code", "op": "equals", "value": "2823-3"}, {"field": "value", "op": "gt", "value": 5.5},
                    {"field": "value", "op": "lte", "value": 6.0}],
     "message": "Potassium above 5.5 mmol/L - demo rule, not clinically validated"},
    {"name": "Potassium low (demo rule)", "severity": "high",
     "conditions": [{"field": "test_code", "op": "equals", "value": "2823-3"}, {"field": "value", "op": "lt", "value": 3.5}],
     "message": "Potassium below 3.5 mmol/L - demo rule, not clinically validated"},
    {"name": "Potassium above range (demo rule)", "severity": "medium",
     "conditions": [{"field": "test_code", "op": "equals", "value": "2823-3"}, {"field": "value", "op": "gt", "value": 5.1},
                    {"field": "value", "op": "lte", "value": 5.5}],
     "message": "Potassium above the 5.1 mmol/L reference range - demo rule"},
    {"name": "Flagged by the lab (demo rule)", "severity": "medium",
     "conditions": [{"field": "flag", "op": "in", "value": ["H", "L", "HH", "LL"]},
                    {"field": "test_code", "op": "not_in", "value": ["2823-3"]}],
     "message": "Outside the lab's reference range - demo rule"},
]


RECENT = {"field": "resulted_at", "op": "newer_than_days", "value": 3}  # only results from the last 3 days
for _rule in LAB_RULES:
    _rule["conditions"].append(RECENT)


def lab_coordinator(ids: dict[str, Any]) -> dict[str, Any]:
    return {"name": "Lab & Results Coordinator", "description": "New lab results -> demo rules -> one task per result "
                                                               "for the physician, and the closed-loop record.",
            "definition": _graph([
                _node("start", "start", "Check new results"),
                _node("results", "fhir", "Lab results in the EHR", _fhir(
                    ids, action="search", resource_type="Observation", params={"category": "laboratory"},
                    max_results=500)),
                _node("seen", "objects", "Results already followed up", {
                    "types": ["lab_followup"], "request": {"action": "find", "type": "lab_followup", "limit": 200}}),
                _node("new", "reconcile", "Only new results", {
                    "left_rows": '{{ $node["results"].json.rows }}', "right_rows": '{{ $node["seen"].json.rows }}',
                    "left_name": "results", "right_name": "followups", "left_key": "id",
                    "right_key": "observation_id", "loose": False}),
                _node("rules", "check_rules", "Demo rules", {
                    "rows": '{{ $node["new"].json.only_in_results }}', "rules": LAB_RULES, "id_field": "id"}),
                _node("any", "if", "Anything to follow up?", {
                    "condition": '{{ $node["rules"].json.violation_count > 0 }}'}),
                _node("tasks", "create_task", "One task per result", {
                    # deterministic: the dedupe key comes from the result id, never from the AI
                    "rows": '{{ $node["rules"].json.violations }}',
                    "title": "Review {row.test_name} {row.value} {row.unit} - EHR patient {row.patient}",
                    "details": "{message}. Resulted {row.resulted_at}; reference range {row.reference_range}; "
                               "lab flag {row.flag}; observation {record}.",
                    "assignee": PHYSICIAN, "priority_field": "severity", "dedupe_key": "lab:{record}",
                    "due_in_days": 0}),
                _node("coordinator", "agent", "Lab & Results Coordinator", _agent(
                    ids, "lab_coordinator",
                    'Results that need follow-up (JSON): {{ json_dumps($node["rules"].json.violations) }}\n'
                    'Tasks already created for them (JSON): {{ json_dumps($node["tasks"].json) }}',
                    [_objects_tool("find_patient", "Find the practice's patient by fhir_id.", ["patient"])],
                    steps=12, json_output=True)),
                _node("record", "update_records", "Record the follow-ups", {
                    "data_source_id": ids["store_id"], "action": "apply", "operation": "insert",
                    "table": "lab_followups", "rows": '{{ $node["coordinator"].json.json.followups }}'}),
                _node("end", "end", "Done"),
                _node("nothing", "end", "Nothing new"),
            ], edges=[("start", "results"), ("results", "seen"), ("seen", "new"), ("new", "rules"), ("rules", "any"),
                      ("any", "tasks", "true"), ("tasks", "coordinator"), ("coordinator", "record"), ("record", "end"),
                      ("any", "nothing", "false")])}


def lab_step(ids: dict[str, Any]) -> dict[str, Any]:
    """The physician closes the loop on a result: acknowledge -> decide -> patient notified."""
    key = '{{ $node["ask"].json.followup_id }}'

    def write(node_id, label, row):
        return _node(node_id, "update_records", label, {"data_source_id": ids["store_id"], "action": "apply",
                                                         "operation": "update", "table": "lab_followups",
                                                         "rows": [{"followup_id": key, **row}]})
    return {"name": "Lab result - close the loop", "description": "Record a step on a lab follow-up: acknowledge, "
                                                                 "decide (with your decision), patient notified.",
            "definition": _graph([
                _node("start", "start", "Follow-up and step"),
                _node("ask", "set", "The form", {"fields": {
                    "followup_id": "{{ $input.followup_id }}", "step": "{{ $input.step }}",
                    "decision": '{{ $input.decision if "decision" in $input else "" }}'}}),
                _node("current", "objects", "The follow-up now", {"types": ["lab_followup"], "request": {
                    "action": "get", "type": "lab_followup", "key": '{{ $node["ask"].json.followup_id }}'}}),
                _node("step", "switch", "Which step (only in order: acknowledge, decide, notified)", {"cases": [
                    {"id": "acknowledge", "condition": '{{ $node["ask"].json.step == "acknowledge" and ($node["current"].json.rows[0].status if $node["current"].json.rows else "") == "open" }}'},
                    {"id": "decide", "condition": '{{ $node["ask"].json.step == "decide" and ($node["current"].json.rows[0].status if $node["current"].json.rows else "") == "acknowledged" '
                                                  'and len($node["ask"].json.decision.strip()) > 0 }}'},
                    {"id": "notified", "condition": '{{ $node["ask"].json.step == "notified" and ($node["current"].json.rows[0].status if $node["current"].json.rows else "") == "decided" }}'}]}),
                write("ack", "Acknowledged", {"status": "acknowledged", "acknowledged_at": "{{ $now }}"}),
                write("decide", "Decision recorded", {"status": "decided", "decision": '{{ $node["ask"].json.decision }}'}),
                write("notified", "Patient notified", {"status": "closed", "notified_at": "{{ $now }}"}),
                _node("end_ack", "end", "Done"), _node("end_decide", "end", "Done"), _node("end_notified", "end", "Done"),
                _node("unknown", "end", "Not done: steps go acknowledge -> decide (with a decision) -> notified"),
            ], edges=[("start", "ask"), ("ask", "current"), ("current", "step"), ("step", "ack", "acknowledge"), ("step", "decide", "decide"),
                      ("step", "notified", "notified"), ("step", "unknown", "default"), ("ack", "end_ack"),
                      ("decide", "end_decide"), ("notified", "end_notified")])}


PRACTICE_TYPES = ["patient", "lab_followup", "message", "referral", "appointment", "calendar_block", "care_item",
                  "briefing"]


def _records_sub_agent(ids: dict[str, Any]) -> dict[str, Any]:
    ehr = {"name": "ehr", "description": "Read the EHR (FHIR R4, read-only).",
           "node": {"type": "fhir", "config": {"credential_id": ids["fhir_credential_id"], "max_results": 50}}}
    return {"name": "records_analyst", "description": "Ask the Medical Records Analyst a question about the EHR.",
            "node": {"type": "agent", "config": _agent(ids, "records_sub", "{{ $args.task }}", [ehr], steps=6)}}


def _chief_tools(ids: dict[str, Any]) -> list[dict[str, Any]]:
    return [_objects_tool("practice_objects", "Read the practice's records (patients, lab follow-ups, messages, "
                                              "referrals, appointments, calendar, care items).", PRACTICE_TYPES),
            _records_sub_agent(ids)]


def morning_briefing(ids: dict[str, Any]) -> dict[str, Any]:
    row = {"briefing_id": "BR-{{ $run.id }}", "date": "{{ $now[:10] }}",
           "text": '{{ $node["chief"].json.json.briefing }}', "created_at": "{{ $now }}"}
    return {"name": "Chief of Staff - morning briefing", "description": "The physician's day in two minutes: "
                                                                     "decisions only she can make first.",
            "definition": _graph([
                _node("start", "start", "Every morning"),
                _node("chief", "agent", "Chief of Staff", _agent(
                    ids, "chief_of_staff", 'Prepare this morning\'s briefing. Answer with JSON only: '
                                           '{"briefing": "<the briefing as plain text with line breaks>"}',
                    _chief_tools(ids), steps=14, json_output=True)),
                _node("save", "update_records", "Save the briefing", {
                    "data_source_id": ids["store_id"], "action": "apply", "operation": "insert",
                    "table": "briefings", "rows": [row]}),
                _node("end", "end", "Briefing"),
            ])}


def chief_of_staff_chat(ids: dict[str, Any]) -> dict[str, Any]:
    return {"name": "Chief of Staff", "description": "Ask about your day, a patient or the practice (chat).",
            "definition": _graph([
                _node("chat", "chat_trigger", "Your question"),
                _node("chief", "agent", "Chief of Staff", _agent(
                    ids, "chief_of_staff", "{{ $trigger.message }}", _chief_tools(ids), steps=12, memory=True)),
                _node("end", "end", "Answer"),
            ])}


WORKING_HOURS = {day: [["09:00", "17:00"]] for day in ("mon", "tue", "wed", "thu", "fri")}


def scheduling(ids: dict[str, Any]) -> dict[str, Any]:
    """Exact calendar maths (no AI): the physician's appointments and ED shifts are busy; the first free slot is
    proposed, and booked only after her approval."""
    ask = '{{ $node["ask"].json.'
    slot = '{{ $node["slots"].json.rows[0].'
    return {"name": "Scheduling Coordinator", "description": "Finds the first free slot (never during an ED shift) "
                                                            "and books it after your approval.",
            "definition": _graph([
                _node("start", "start", "Patient and reason"),
                _node("ask", "set", "The request", {"fields": {
                    "patient_id": "{{ $input.patient_id }}", "reason": "{{ $input.reason }}",
                    "minutes": '{{ int($input.minutes) if "minutes" in $input and $input.minutes else 30 }}'}}),
                _node("booked", "objects", "Booked appointments", {"types": ["appointment"], "request": {
                    "action": "find", "type": "appointment", "limit": 200,
                    "filters": [{"property": "status", "op": "=", "value": "booked"}]}}),
                _node("shifts", "objects", "ED shifts", {"types": ["calendar_block"], "request": {
                    "action": "find", "type": "calendar_block", "limit": 200,
                    "filters": [{"property": "kind", "op": "=", "value": "ed_shift"}]}}),
                _node("slots", "schedule", "First free slots", {
                    "action": "find_slots", "busy_rows": '{{ $node["booked"].json.rows + $node["shifts"].json.rows }}',
                    "start_field": "starts_at", "end_field": "ends_at", "duration_minutes": ask + 'minutes }}',
                    "timezone": ids.get("timezone", "Asia/Kolkata"), "days": 10, "working_hours": WORKING_HOURS, "breaks": [["13:00", "14:00"]],
                    "buffer_minutes": 0, "step_minutes": 30, "max_slots": 3, "not_before": "{{ $now }}"}),
                _node("found", "if", "A free slot?", {"condition": '{{ $node["slots"].json.slot_count > 0 }}'}),
                _node("confirm", "approval", "Book this slot?", {
                    "message": "Book the first free slot (see 'First free slots' below) for this patient? "
                               "It is never during an ED shift."}),
                _node("book", "update_records", "Book it", {
                    "data_source_id": ids["store_id"], "action": "apply", "operation": "insert",
                    "table": "appointments", "rows": [{
                        "appointment_id": "A-S{{ $run.id }}", "patient_id": ask + "patient_id }}",
                        "starts_at": slot + "start }}", "ends_at": slot + "end }}", "kind": "visit",
                        "status": "booked", "reason": ask + "reason }}"}]}),
                _node("end", "end", "Booked"),
                _node("not_booked", "end", "Not booked"),
                _node("none_free", "end", "No free slot in the next 10 days"),
            ], edges=[("start", "ask"), ("ask", "booked"), ("booked", "shifts"), ("shifts", "slots"),
                      ("slots", "found"), ("found", "confirm", "true"), ("found", "none_free", "false"), ("confirm", "book", "approved"), ("book", "end"),
                      ("confirm", "not_booked", "rejected")])}


def documentation(ids: dict[str, Any]) -> dict[str, Any]:
    note = '{{ $node["note"].json.json.'
    draft_id = "D-{{ $run.id }}"
    return {"name": "Clinical Documentation Assistant", "description": "Call transcript -> draft SOAP note -> your "
                                                                      "approval -> final note and follow-up tasks.",
            "definition": _graph([
                _node("start", "start", "Today's call"),
                # the simulated transcript is Asha Sharma's call, so the note is always filed under her
                _node("ask", "set", "The patient", {"fields": {"patient_id": "P001"}}),
                _node("call", "read_document", "Read the call transcript", {
                    "file": ids["transcript"], "action": "text", "ocr": "off"}),
                _node("note", "agent", "Draft the note", _agent(
                    ids, "documentation",
                    'Patient {{ $node["ask"].json.patient_id }}. Transcript:\n{{ $node["call"].json.text }}',
                    [], steps=2, json_output=True)),
                _node("save", "update_records", "Save the draft", {
                    "data_source_id": ids["store_id"], "action": "apply", "operation": "insert",
                    "table": "encounter_drafts", "rows": [{
                        "draft_id": draft_id, "patient_id": '{{ $node["ask"].json.patient_id }}',
                        "created_at": "{{ $now }}", "source": "phone call", "subjective": note + "subjective }}",
                        "objective": note + "objective }}", "assessment": note + "assessment }}",
                        "plan": note + "plan }}", "status": "draft"}]}),
                _node("review", "approval", "Dr. Rao reviews the draft", {
                    "message": "Review the draft note (see 'Draft the note' below, also on the Patients page); approve "
                               "to finalise it and create its follow-up tasks."}),
                _node("final", "update_records", "Finalise the note", {
                    "data_source_id": ids["store_id"], "action": "apply", "operation": "update",
                    "table": "encounter_drafts", "rows": [{"draft_id": draft_id, "status": "final"}]}),
                _node("tasks", "create_task", "Follow-up tasks", {
                    "rows": note + "follow_ups }}", "title": "{title}", "details": "{details}",
                    "priority_field": "priority", "assignee": "{assignee}", "dedupe_key": "note:" + draft_id + ":{title}"}),
                _node("end", "end", "Final"),
                _node("kept", "end", "Draft kept, not final"),
            ], edges=[("start", "ask"), ("ask", "call"), ("call", "note"), ("note", "save"), ("save", "review"),
                      ("review", "final", "approved"), ("final", "tasks"), ("tasks", "end"),
                      ("review", "kept", "rejected")])}


OVERDUE_SQL = ("select c.item_id, p.patient_id, p.name, p.phone, c.description, c.due_on "
               "from care_items c join patients p on p.patient_id = c.patient_id "
               "where c.status = 'overdue' and not p.sms_opt_out order by c.due_on")


def engagement(ids: dict[str, Any]) -> dict[str, Any]:
    return {"name": "Patient Engagement Coordinator", "description": "Overdue tests and screenings -> reminder SMS "
                                                                    "drafts (never to people who opted out) -> your "
                                                                    "approval -> tasks for the front desk to send.",
            "definition": _graph([
                _node("start", "start", "Find overdue care"),
                _node("due", "database", "Overdue care (patients who accept SMS)", {
                    "data_source_id": ids["store_id"], "action": "query", "sql": OVERDUE_SQL}),
                _node("drafts", "draft_message", "Draft reminders", {
                    **_ai(ids), "rows": '{{ $node["due"].json.rows }}', "channel": "sms", "tone": "friendly",
                    "purpose": "service", "contact_field": "phone", "sender": "Dr. Neha Rao's office",
                    "brief": "Remind the patient, by first name, that their {description} is overdue and ask them to "
                             "reply or call the office to book it. No medical details beyond the item's name."}),
                _node("approve", "approval", "Approve the reminders", {
                    "message": "Reminder SMS drafts are ready (see 'Draft reminders' below; patients who opted out "
                               "were left out). Approve to hand them to the front desk to send."}),
                _node("send", "create_task", "Front desk sends them", {
                    "rows": '{{ $node["drafts"].json.rows }}', "title": "Send reminder SMS to {name} ({patient_id})",
                    "details": "To {phone}: {draft_body}", "assignee": "Front desk", "priority": "normal",
                    "dedupe_key": "remind:{item_id}"}),
                _node("end", "end", "Handed to the front desk"),
                _node("held", "end", "Not sent"),
            ], edges=[("start", "due"), ("due", "drafts"), ("drafts", "approve"), ("approve", "send", "approved"),
                      ("send", "end"), ("approve", "held", "rejected")])}


def care_plan(ids: dict[str, Any]) -> dict[str, Any]:
    ehr = {"name": "ehr", "description": "Read the EHR (FHIR R4, read-only), e.g. ServiceRequest orders.",
           "node": {"type": "fhir", "config": {"credential_id": ids["fhir_credential_id"], "max_results": 50}}}
    return {"name": "Care Plan & Navigation", "description": "Finds stalled referrals and overdue care, and sets the "
                                                            "follow-ups in motion (chat).",
            "definition": _graph([
                _node("chat", "chat_trigger", "Your question"),
                _node("navigator", "agent", "Care Plan & Navigation", _agent(
                    ids, "care_plan", "{{ $trigger.message }}",
                    [_objects_tool("practice_objects", "Read referrals, care items, appointments and patients.",
                                   ["patient", "referral", "care_item", "appointment"]), ehr, _task_tool()],
                    steps=12, memory=True)),
                _node("end", "end", "Answer"),
            ])}


def workflows(ids: dict[str, Any]) -> list[dict[str, Any]]:
    return [receptionist(ids), records_analyst(ids), lab_coordinator(ids), lab_step(ids), morning_briefing(ids),
            chief_of_staff_chat(ids), scheduling(ids), documentation(ids), engagement(ids), care_plan(ids)]
