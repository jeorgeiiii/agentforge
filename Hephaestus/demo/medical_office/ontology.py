"""The demo's object types over the "Practice operations" store, and which tables agents may write.

Rule of the platform: a table that has ontology actions can be changed by a workflow only after a person's approval
in that run. So tables the agents log into (messages, lab_followups, briefings, encounter_drafts) have no actions and
are listed as writable without approval; the physician's own one-click changes (log a referral follow-up, mark a care
item done, book an appointment - with approval) are actions.
"""

from __future__ import annotations

from typing import Any

T, N, D, DT, B, ID = "text", "number", "date", "datetime", "boolean", "id"

TYPES: dict[str, dict[str, Any]] = {
    "patient": {"table": "patients", "label": "Patient", "key": "patient_id",
                "props": {"patient_id": ID, "fhir_id": T, "mrn": T, "name": T, "birth_date": D, "sex": T, "phone": T,
                          "preferred_contact": T, "sms_opt_out": B, "physician": T}},
    "appointment": {"table": "appointments", "label": "Appointment", "key": "appointment_id",
                    "props": {"appointment_id": ID, "patient_id": ID, "starts_at": DT, "ends_at": DT, "kind": T,
                              "status": T, "reason": T}},
    "calendar_block": {"table": "calendar_blocks", "label": "Calendar block", "key": "block_id",
                       "props": {"block_id": ID, "physician": T, "kind": T, "starts_at": DT, "ends_at": DT}},
    "message": {"table": "messages", "label": "Patient message", "key": "message_id",
                "props": {"message_id": ID, "patient_id": ID, "received_at": DT, "channel": T, "direction": T,
                          "body": T, "category": T, "urgency": T, "status": T, "handled_by": T}},
    "referral": {"table": "referrals", "label": "Referral", "key": "referral_id",
                 "props": {"referral_id": ID, "patient_id": ID, "specialty": T, "reason": T, "sent_on": D,
                           "status": T, "appointment_on": D, "last_contact_on": D, "fhir_id": T}},
    "care_item": {"table": "care_items", "label": "Care item", "key": "item_id",
                  "props": {"item_id": ID, "patient_id": ID, "kind": T, "description": T, "due_on": D, "status": T}},
    "lab_followup": {"table": "lab_followups", "label": "Lab follow-up", "key": "followup_id",
                     "props": {"followup_id": ID, "patient_id": ID, "observation_id": T, "test": T, "value": T,
                               "flag": T, "status": T, "task_id": T, "acknowledged_at": DT, "decision": T,
                               "notified_at": DT}},
    "briefing": {"table": "briefings", "label": "Briefing", "key": "briefing_id",
                 "props": {"briefing_id": ID, "date": D, "text": T, "created_at": DT}},
    "encounter_draft": {"table": "encounter_drafts", "label": "Encounter note", "key": "draft_id",
                        "props": {"draft_id": ID, "patient_id": ID, "created_at": DT, "source": T, "subjective": T,
                                  "objective": T, "assessment": T, "plan": T, "status": T}},
}

ACTIONS: dict[str, list[dict[str, Any]]] = {
    "referral": [{"name": "log_follow_up", "label": "Log a follow-up call", "kind": "update",
                  "inputs": [{"property": "last_contact_on", "required": True}], "set": {"status": "chasing"},
                  "approval": False}],
    "care_item": [{"name": "mark_done", "label": "Mark done", "kind": "update", "set": {"status": "done"},
                   "approval": False}],
    "appointment": [{"name": "book_appointment", "label": "Book appointment", "kind": "create",
                     "inputs": [{"property": "appointment_id", "required": True},
                                {"property": "patient_id", "required": True},
                                {"property": "starts_at", "required": True}, {"property": "ends_at", "required": True},
                                {"property": "reason", "required": True}],
                     "set": {"status": "booked", "kind": "visit"}, "approval": True}],
}

# tables agents write in their own runs, no approval needed (key column, columns they may update / insert)
AGENT_WRITABLE = {
    "messages": ("message_id", ["category", "urgency", "status", "handled_by"]),
    "lab_followups": ("followup_id", ["status", "task_id", "acknowledged_at", "decision", "notified_at"]),
    "briefings": ("briefing_id", ["text"]),
    "encounter_drafts": ("draft_id", ["subjective", "objective", "assessment", "plan", "status"]),
}


def definition(store_id: int) -> dict[str, Any]:
    types = {}
    for name, spec in TYPES.items():
        entry: dict[str, Any] = {
            "label": spec["label"], "key": spec["key"],
            "properties": {p: {"type": kind} for p, kind in spec["props"].items()},
            "mappings": [{"data_source_id": store_id, "table": spec["table"],
                          "columns": {p: p for p in spec["props"]}}]}
        if name in ACTIONS:
            entry["actions"] = ACTIONS[name]
        types[name] = entry
    links = [{"name": f"{name}_patient", "from": name, "to": "patient", "via": "patient_id",
              "label": f"{TYPES[name]['label']} → Patient"}
             for name, spec in TYPES.items() if name != "patient" and "patient_id" in spec["props"]]
    return {"types": types, "links": links}


def agent_writable(columns_by_table: dict[str, list[str]]) -> dict[str, Any]:
    """The owner's writable rules for the agent-written tables (all columns insertable)."""
    return {table: {"key": key, "update": update, "insert": list(columns_by_table[table]), "approval": False}
            for table, (key, update) in AGENT_WRITABLE.items()}
