"""The Physician Command Center app: what Dr. Rao opens in the morning. Pages: Today, Patients (+ a patient page),
Labs, Messages, Schedule. Synthetic data - the app says so on every page."""

from __future__ import annotations

from typing import Any

APP_NAME, APP_SLUG = "Physician Command Center", "command-center"
THEME = {"primary": "#0F766E", "mode": "light", "corners": "default", "density": "comfortable"}
BANNER = "**Synthetic demo data** - invented patients, not clinically reviewed."


def _block(block_id: str, block_type: str, width: int, **config: Any) -> dict[str, Any]:
    return {"id": block_id, "type": block_type, "width": width, "config": config}


def _row(*blocks: dict[str, Any]) -> dict[str, Any]:
    return {"blocks": list(blocks)}


def _sql(query_id: str, name: str, store: int, sql: str, limit: int = 50) -> dict[str, Any]:
    return {"id": query_id, "name": name, "data_source_id": store, "mode": "sql", "sql": sql, "limit": limit}


def definition(ids: dict[str, Any]) -> dict[str, Any]:
    store, wf = ids["store_id"], ids["workflows"]
    queries = [
        _sql("unanswered", "Unanswered messages", store, "select count(*) as n from messages where status = 'new'", 1),
        _sql("open_labs", "Open lab follow-ups", store,
             "select count(*) as n from lab_followups where status <> 'closed'", 1),
        _sql("stalled", "Referrals waiting over 14 days", store,
             "select count(*) as n from referrals where status in ('sent', 'chasing') "
             "and (appointment_on is null) and sent_on < current_date - 14", 1),
        _sql("briefing", "Latest briefing", store,
             "select date, text from briefings order by created_at desc limit 1", 1),
        _sql("labs", "Lab follow-ups", store,
             "select f.followup_id, p.name as patient, f.test, f.value, f.flag, f.status, f.decision "
             "from lab_followups f left join patients p on p.patient_id = f.patient_id "
             "order by case f.status when 'open' then 0 when 'acknowledged' then 1 when 'decided' then 2 else 3 end, "
             "f.followup_id desc", 100),
        _sql("notes", "Encounter notes", store,
             "select d.draft_id, p.name as patient, d.status, d.subjective, d.plan from encounter_drafts d "
             "left join patients p on p.patient_id = d.patient_id order by d.created_at desc", 50),
        _sql("messages", "Patient messages", store,
             "select received_at, channel, category, urgency, status, body from messages "
             "order by received_at desc", 100),
    ]
    today = {"id": "today", "title": "Today", "path": "today", "rows": [
        _row(_block("banner", "text", 12, markdown=BANNER)),
        _row(_block("m_tasks", "metric", 3, label="Open tasks", count="open_tasks"),
             _block("m_labs", "metric", 3, label="Lab results to close", query_id="open_labs"),
             _block("m_msgs", "metric", 3, label="Unanswered messages", query_id="unanswered"),
             _block("m_refs", "metric", 3, label="Referrals waiting 14+ days", query_id="stalled")),
        _row(_block("brief", "table", 8, title="Morning briefing", query_id="briefing", page_size=5),
             _block("brief_run", "agent_form", 4, title="Prepare this morning's briefing",
                    agent_id=wf["Chief of Staff - morning briefing"], submit_label="Prepare briefing", show_output=False)),
        _row(_block("tasks", "task_list", 6, title="Your tasks", status="active", limit=20),
             _block("chief", "agent_chat", 6, title="Ask your Chief of Staff", agent_id=wf["Chief of Staff"],
                    placeholder="What needs me today?")),
        _row(_block("referrals", "object_table", 12, title="Referrals", object_type="referral",
                    properties=["referral_id", "patient_id", "specialty", "sent_on", "status", "appointment_on",
                                "last_contact_on"], page_size=10, row_actions=["log_follow_up"])),
    ]}
    patients = {"id": "patients", "title": "Patients", "path": "patients", "rows": [
        _row(_block("banner_p", "text", 12, markdown=BANNER)),
        _row(_block("pt_search", "object_search", 12, title="Search patients (by meaning or words)",
                    object_type="patient", properties=["patient_id", "name", "birth_date", "physician"],
                    open_page="patient", placeholder="e.g. Sharma, or a physician's name", limit=10)),
        _row(_block("pt_table", "object_table", 12, title="Patients", object_type="patient",
                    properties=["patient_id", "name", "birth_date", "sex", "preferred_contact"], searchable=True,
                    page_size=20, open_page="patient")),
    ]}
    patient = {"id": "patient", "title": "Patient record", "path": "patient", "rows": [
        _row(_block("pt_detail", "object_detail", 8, title="Patient", object_type="patient",
                    properties=["patient_id", "name", "birth_date", "sex", "phone", "physician"],
                    links=["referral_patient", "lab_followup_patient", "message_patient", "care_item_patient",
                           "appointment_patient"]),
             _block("prep", "agent_form", 4, title="Prepare me for this patient",
                    agent_id=wf["Medical Records Analyst"], submit_label="Prepare summary", show_output=True)),
    ]}
    patients["rows"] += [
        _row(_block("notes", "table", 8, title="Encounter notes (drafts need your approval)", query_id="notes",
                    page_size=10),
             _block("doc", "agent_form", 4, title="Draft a note from today's call (simulated transcript)",
                    agent_id=wf["Clinical Documentation Assistant"], submit_label="Draft note", show_output=False)),
        _row(_block("care", "agent_chat", 12, title="Care Plan & Navigation", agent_id=wf["Care Plan & Navigation"],
                    placeholder="Which referrals are stuck?")),
    ]
    labs = {"id": "labs", "title": "Labs", "path": "labs", "rows": [
        _row(_block("banner_l", "text", 12, markdown=BANNER + " Lab rules are demo rules, not clinically validated.")),
        _row(_block("lab_table", "table", 8, title="Lab follow-ups (closed loop)", query_id="labs", page_size=20),
             _block("lab_check", "agent_form", 4, title="Check for new results now",
                    agent_id=wf["Lab & Results Coordinator"], submit_label="Check now", show_output=False)),
        _row(_block("lab_step", "agent_form", 12, title="Close the loop: acknowledge, decide, patient notified",
                    agent_id=wf["Lab result - close the loop"], submit_label="Record step", show_output=False)),
    ]}
    messages = {"id": "messages", "title": "Messages", "path": "messages", "rows": [
        _row(_block("banner_m", "text", 12, markdown=BANNER + " The patient line below is simulated: you type as the "
                                                             "patient.")),
        _row(_block("line", "agent_chat", 6, title="Patient line (simulated)", agent_id=wf["Receptionist"],
                    placeholder="Write as a patient…"),
             _block("msg_table", "table", 6, title="Messages", query_id="messages", page_size=15)),
        _row(_block("remind", "agent_form", 12, title="Overdue care: draft reminders (never to people who opted out)",
                    agent_id=wf["Patient Engagement Coordinator"], submit_label="Draft reminders", show_output=True)),
    ]}
    schedule = {"id": "schedule", "title": "Schedule", "path": "schedule", "rows": [
        _row(_block("banner_s", "text", 12, markdown=BANNER + " Tuesdays and Thursdays are ED shifts (07:00-19:00).")),
        _row(_block("appts", "object_table", 8, title="Appointments", object_type="appointment",
                    properties=["appointment_id", "patient_id", "starts_at", "ends_at", "reason", "status"],
                    page_size=15),
             _block("book", "agent_form", 4, title="Find a slot and book it (after your approval)",
                    agent_id=wf["Scheduling Coordinator"], submit_label="Find a slot", show_output=True)),
        _row(_block("calendar", "object_table", 12, title="Your calendar", object_type="calendar_block",
                    properties=["kind", "starts_at", "ends_at"], page_size=10)),
    ]}
    return {"pages": [today, patients, patient, labs, messages, schedule], "queries": queries}
