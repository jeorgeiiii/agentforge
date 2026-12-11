"""Specs for the built-in node types. Executors are attached by the worker."""

import re
from typing import Any

from .connectors import get_connector, is_connector, tool_config_errors
from .ai_blocks import CHANNELS, TONES, normalise_categories
from .data_blocks import FORMATS, OPERATORS, SEVERITIES
from .schedule_blocks import DAYS
from .consent import CHANNELS as CONSENT_CHANNELS, MODES as CONSENT_MODES, PURPOSES as CONSENT_PURPOSES
from .document_blocks import normalise_fields
from .fhir import check_id, check_params, check_resource_type
from .timezones import is_timezone
from .agent_rules import NO_AI_SQL_MESSAGE, is_ai_sql_tool
from .mcp import validate_mcp_tool_config
from .registry import NodeTypeSpec, register_config_validator, register_node_type, validate_node_config

_STR = {"type": "string"}
# Node types an agent may use as tools (no triggers / flow control).
MAX_AGENT_DEPTH = 3  # supervisor -> worker -> sub-worker (enforced at compile time and at runtime)
AGENT_TOOL_NODE_TYPES = ("http", "template", "set", "llm", "agent", "database", "create_task", "fhir", "consent",
                         "knowledge", "objects")  # "agent" = sub-agent
DATABASE_ACTIONS = {"query": "Run a query (SELECT)", "list_tables": "List tables",
                    "describe_table": "Describe a table"}
_TOOL_NAME = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")

BUILTIN_SPECS: list[NodeTypeSpec] = [
    # ----- entry / exit ---------------------------------------------------
    NodeTypeSpec("start", "Start", "trigger", "Entry point; passes the run input through.", is_entry=True),
    NodeTypeSpec("trigger", "Trigger (legacy)", "trigger", "Alias of Start kept for older graphs.", is_entry=True),
    NodeTypeSpec("manual_trigger", "Manual Trigger", "trigger", "Started from the editor's Run button.", is_entry=True),
    NodeTypeSpec(
        "webhook_trigger", "Webhook Trigger", "trigger",
        "Starts the graph when its unique URL receives an HTTP request.",
        parameters={"type": "object", "properties": {
            "method": {"type": "string", "enum": ["GET", "POST", "ANY"]},
            "response_mode": {"type": "string", "enum": ["immediately", "last_node"]},
        }},
        is_entry=True,
    ),
    NodeTypeSpec(
        "schedule_trigger", "Schedule Trigger", "trigger",
        "Starts the graph on a cron expression or fixed interval.",
        parameters={"type": "object", "properties": {
            "cron": {"type": "string", "minLength": 1},
            "interval_seconds": {"type": "integer", "minimum": 60},
        }},
        is_entry=True,
    ),
    NodeTypeSpec(
        "chat_trigger", "Chat Trigger", "trigger",
        "Starts the graph for each message sent to its chat endpoint.",
        is_entry=True,
    ),
    NodeTypeSpec("end", "End", "core", "Marks where a run finishes; returns its input as the run output.", is_end=True),
    NodeTypeSpec("output", "Output (legacy)", "core", "Alias of End kept for older graphs.", is_end=True),
    # ----- core / data ----------------------------------------------------
    NodeTypeSpec(
        "template", "Template", "data", "Renders a Jinja template.",
        parameters={"type": "object", "required": ["template"], "properties": {"template": _STR}},
    ),
    NodeTypeSpec(
        "http", "HTTP Request", "integration", "Calls a public HTTP(S) endpoint.",
        parameters={"type": "object", "required": ["url"], "properties": {
            "url": {"type": "string", "minLength": 1},
            "method": {"type": "string", "enum": ["GET", "POST", "PUT", "PATCH", "DELETE"]},
            "headers": {"type": "object"},
            "body": {},
            "credential_id": {"type": "integer"},
            "auth_type": {"type": "string", "enum": ["none", "bearer", "header", "basic"]},
            "auth_header_name": _STR,
            # files (cluster 19): save the response as a file / send a stored file as the body
            "response_format": {"type": "string", "enum": ["auto", "file"]},
            "body_file": {},  # a {"$file": {...}} reference, usually an expression like {{ $json.file }}
        }},
    ),
    NodeTypeSpec(
        "set", "Set Fields", "data", "Builds a new object from key/value pairs (values may be expressions).",
        parameters={"type": "object", "required": ["fields"], "properties": {
            "fields": {"type": "object"},
            "keep_input": {"type": "boolean"},
        }},
    ),
    NodeTypeSpec("noop", "No-op", "core", "Passes its input through unchanged."),
    # ----- AI -------------------------------------------------------------
    NodeTypeSpec(
        "llm", "LLM Chat Model", "ai",
        "Sends a prompt to an OpenAI-compatible chat-completions API (Groq, OpenAI, ...) "
        "and returns the reply plus token usage.",
        parameters={"type": "object", "required": ["prompt", "model", "credential_id"], "properties": {
            "prompt": {"type": "string", "minLength": 1},
            "system": _STR,
            "model": {"type": "string", "minLength": 1},
            "base_url": {"type": "string", "minLength": 1},  # default https://api.openai.com/v1
            "credential_id": {"type": "integer"},
            "temperature": {"type": "number", "minimum": 0, "maximum": 2},
            "max_tokens": {"type": "integer", "minimum": 1, "maximum": 128_000},
            "json_output": {"type": "boolean"},
        }},
    ),
    NodeTypeSpec(
        "agent", "AI Agent", "ai",
        "An LLM that can call tools in a loop until it has an answer. Each tool is a node "
        "(HTTP, Template, Set, LLM) whose parameters can use the model's arguments as $args.",
        parameters={"type": "object", "required": ["prompt", "model", "credential_id"], "properties": {
            "prompt": {"type": "string", "minLength": 1},
            "system": _STR,
            "model": {"type": "string", "minLength": 1},
            "base_url": {"type": "string", "minLength": 1},
            "credential_id": {"type": "integer"},
            "temperature": {"type": "number", "minimum": 0, "maximum": 2},
            "max_tokens": {"type": "integer", "minimum": 1, "maximum": 128_000},
            "max_steps": {"type": "integer", "minimum": 1, "maximum": 50},
            # how much of each tool result the AI sees (smaller = cheaper, fits free AI plans)
            "max_tool_result_chars": {"type": "integer", "minimum": 500, "maximum": 100_000},
            # your AI plan's per-request token limit (e.g. 8000 on Groq's free plan): requests are trimmed to fit
            "context_budget_tokens": {"type": "integer", "minimum": 2000, "maximum": 2_000_000},
            "max_total_tokens": {"type": "integer", "minimum": 100},
            "json_output": {"type": "boolean"},
            # integration tools that send or change things (Slack message, GitHub issue ...) need this
            "allow_writes": {"type": "boolean"},
            "cite_sources": {"type": "boolean", "title": "Cite company records (each fact -> [type:key], checked by code - only for Business objects data, not web search)"},
            # Safety layers (agentforge_core/safety.py): input = prompt-injection check of outside text; output = check
            # of what leaves (final answer, messages to send). off | flag (mark it, carry on) | block (stop it)
            "safety": {"type": "object", "properties": {
                "input": {"type": "string", "enum": ["off", "flag", "block"]},
                "output": {"type": "string", "enum": ["off", "flag", "block"]},
                "model_checks": {"type": "boolean"}}},
            # Skills (SKILL.md) from the workspace's Skills page: always = in every run; when_needed = read on demand
            "skills": {"type": "array", "maxItems": 20, "items": {"type": "object", "required": ["id"], "properties": {
                "id": {"type": "integer"}, "mode": {"type": "string", "enum": ["always", "when_needed"]}}}},
            # Conversation memory across runs, per chat session.
            "memory": {"type": "object", "properties": {
                # window = last N messages | buffer = whole chat (token-trimmed) |
                # summary = running LLM summary of older messages + the newest ones verbatim
                "type": {"type": "string", "enum": ["none", "window", "buffer", "summary"]},
                # which conversation this run belongs to; default {{ $trigger.session_id }} (chat trigger)
                "session_id": {"type": "string", "minLength": 1},
                "window": {"type": "integer", "minimum": 1, "maximum": 100},  # messages kept for "window"
                "max_tokens": {"type": "integer", "minimum": 100, "maximum": 200_000},  # history budget
                "keep_recent": {"type": "integer", "minimum": 2, "maximum": 50},  # "summary": raw tail kept
                "redact_pii": {"type": "boolean"},  # mask emails / phones / card numbers before saving
            }},
            "tools": {"type": "array", "items": {
                # description may be left out for integration tools (it is generated from the action)
                "type": "object", "required": ["name", "node"],
                "properties": {
                    "name": {"type": "string", "minLength": 1, "maxLength": 64},
                    "description": {"type": "string", "minLength": 1},
                    "parameters": {"type": "object"},  # JSON schema of the arguments
                    "node": {"type": "object", "required": ["type"], "properties": {
                        # a built-in tool type (AGENT_TOOL_NODE_TYPES) or any integration (slack, wikipedia ...)
                        "type": {"type": "string", "minLength": 1},
                        "config": {"type": "object"},
                    }},
                },
            }},
        }},
        runs_in="workflow",
    ),
    # ----- company data ---------------------------------------------------
    NodeTypeSpec(
        "database", "Company database", "data",
        "Reads the company's own database (read-only): run a SELECT, list the tables or describe one table. "
        "As an AI agent tool the AI writes the SELECT itself; it can never change data.",
        parameters={"type": "object", "required": ["data_source_id", "action"], "properties": {
            "data_source_id": {"type": "integer", "title": "Database",
                               "description": "A database connected on the Company data page."},
            "action": {"type": "string", "title": "Action", "enum": list(DATABASE_ACTIONS),
                       "x-enum-labels": DATABASE_ACTIONS},
            "sql": {"type": "string", "title": "SQL query", "x-multiline": True, "x-actions": ["query"],
                    "description": "One SELECT. Put values as :name and fill them below, e.g. "
                                   "SELECT * FROM customers WHERE email = :email"},
            "params": {"type": "object", "title": "Values for :name placeholders", "x-actions": ["query"],
                       "description": 'e.g. {"email": "{{ $input.email }}"} - safer than writing values into the SQL'},
            "table": {"type": "string", "title": "Table", "x-actions": ["describe_table"]},
            "max_rows": {"type": "integer", "minimum": 1, "maximum": 1000, "title": "Most rows to return",
                         "x-actions": ["query"]},
            # Focus for AI agents: list_tables / describe_table only show these (saves tokens on big databases).
            # Not a security boundary - the database login's permissions are.
            # Role agents ask for BUSINESS CONCEPTS (customer_payment, invoice ...); each company's data dictionary
            # says which of its tables hold them - so one role template works on differently built databases.
            "concepts": {"type": "array", "items": {"type": "string"}, "title": "Business concepts (optional)",
                         "description": 'e.g. ["customer_payment", "invoice", "bank_statement_line"]'},
            "tables": {"type": "array", "items": {"type": "string"}, "title": "Only these tables (optional)",
                       "description": 'e.g. ["receipts", "invoices", "bank_transactions"] - the AI sees just these'},
        }},
    ),
    NodeTypeSpec(
        "knowledge", "Knowledge", "data",
        "Looks up a knowledge base: reviewed pages (policies, procedures) first, then passages from documents. "
        "Returns the text with numbered citations, so the next AI block can quote its sources.",
        parameters={"type": "object", "required": ["knowledge_base_id", "query"], "properties": {
            "knowledge_base_id": {"type": "integer", "title": "Knowledge base",
                                  "description": "A knowledge base on the Knowledge page."},
            "query": {"type": "string", "title": "Question", "x-multiline": True,
                      "description": 'What to look up, e.g. "{{ $input.question }}"'},
            "limit": {"type": "integer", "minimum": 1, "maximum": 20, "title": "Most passages to return"},
        }},
    ),
    NodeTypeSpec(
        "objects", "Business objects", "data",
        "Looks up business objects by name - patients, appointments, referrals, invoices - as the workspace's "
        "ontology defines them, instead of SQL: find (with filters), get one by its key, or follow a link "
        "(a patient's referrals). With graph search on: search by meaning, or follow up to 3 links at once "
        "(connections), and count them by a property or per day/week/month (count). Read-only; values are masked "
        "as the ontology says.",
        parameters={"type": "object", "required": ["types"], "properties": {
            "types": {"type": "array", "items": {"type": "string"}, "title": "Object types it may read",
                      "description": 'Fixed when you build, e.g. ["patient", "referral"]'},
            "request": {"type": "object", "title": "Request",
                        "description": '{"action": "find", "type": "referral", "filters": {"status": "open"}}; '
                                       "as an agent tool the AI writes it"},
        }},
    ),
    NodeTypeSpec(
        "classify", "Classify & route", "ai",
        "Puts each item (ticket, email, lead, complaint, claim ...) into ONE of your categories and adds its owner/team. "
        "Works on one text or a whole list (batched, ~25 items per AI call). The AI can only answer with your "
        "categories (else 'other'), gives a confidence and a reason, and treats the text as data, not instructions.",
        parameters={"type": "object", "required": ["categories", "model", "credential_id"], "properties": {
            "categories": {"type": "array", "title": "Categories",
                           "description": '[{"name": "billing", "description": "invoice or GST questions", "route_to": '
                                          '"Accounts team"}, {"name": "delay", "route_to": "Operations"}] or just names'},
            "text": {"type": "string", "title": "Text to classify (one item)", "x-multiline": True,
                     "description": "e.g. {{ $trigger.message }}. Leave empty to classify a list (rows) instead."},
            "rows": {"title": "List to classify (optional)", "description": "e.g. {{ $node[\"Tickets\"].json.rows }}"},
            "text_field": {"type": "string", "title": "Column with the text (for a list)",
                           "description": "e.g. body. Leave empty to use the whole row."},
            "instructions": {"type": "string", "title": "Extra guidance (optional)", "x-multiline": True,
                             "description": "e.g. 'Anything mentioning a refund is billing.'"},
            "allow_other": {"type": "boolean", "title": "Allow 'other' when unsure (default on)"},
            "model": {"type": "string", "minLength": 1},
            "base_url": {"type": "string", "minLength": 1},
            "credential_id": {"type": "integer"},
        }},
    ),
    NodeTypeSpec(
        "mcp", "MCP server tools", "data",
        "Gives an AI agent the READ-ONLY tools of an MCP server your company saved as a key (Saved keys > MCP "
        "server). Only tools the server marks read-only are offered; add it under the agent's tools.",
        parameters={"type": "object", "required": ["credential_id"], "properties": {
            "credential_id": {"type": "integer", "title": "MCP server (saved key)"},
            "tools": {"type": "array", "title": "Only these tools (optional)",
                      "description": 'e.g. ["search_contacts"] - empty means every read-only tool of the server'},
        }},
    ),
    NodeTypeSpec(
        "route_agent", "Route to agent", "ai",
        "Front desk: reads a request and hands it to the ONE published agent of this workspace whose card covers it "
        "(picked from the live agent registry, never a fixed list). The AI only picks; the code checks the pick and "
        "starts that agent as its own run. Requests no agent covers - or that try to steer the choice - are refused.",
        parameters={"type": "object", "required": ["text", "model", "credential_id"], "properties": {
            "text": {"type": "string", "title": "Request", "x-multiline": True, "minLength": 1,
                     "description": "e.g. {{ $trigger.question }} - passed to the chosen agent as input.question"},
            "tags": {"type": "array", "title": "Only agents with these card tags (optional)",
                     "description": 'e.g. ["clinic"] - empty means every published agent of the workspace'},
            "min_confidence": {"type": "string", "title": "Route only when the AI is at least",
                               "enum": ["high", "medium"], "x-enum-labels": {"high": "Sure", "medium": "Fairly sure"}},
            "refusal_message": {"type": "string", "title": "Answer when no agent fits", "x-multiline": True,
                                "description": "Default: I can't help with that here. Please ask a person."},
            "create_task_when_unsure": {"type": "boolean", "title": "Create an Inbox task for a person when no agent fits"},
            "instructions": {"type": "string", "title": "Extra routing guidance (optional)", "x-multiline": True},
            "model": {"type": "string", "minLength": 1},
            "base_url": {"type": "string", "minLength": 1},
            "credential_id": {"type": "integer"},
        }},
        runs_in="workflow",
    ),
    NodeTypeSpec(
        "draft_message", "Draft messages", "ai",
        "Writes English drafts (email, WhatsApp, SMS, letter) from your data - for one recipient or a whole list. "
        "Drafts only: it never sends. Each draft is checked: amounts and references must come from the data, no "
        "leftover placeholders, not too long for the channel. Put an Approval block after it before sending.",
        parameters={"type": "object", "required": ["brief", "channel", "model", "credential_id"], "properties": {
            "brief": {"type": "string", "title": "What should the message do?", "x-multiline": True, "minLength": 1,
                      "description": "e.g. Remind the customer about overdue invoices and ask for payment this week."},
            "channel": {"type": "string", "title": "Channel", "enum": list(CHANNELS)},
            "tone": {"type": "string", "title": "Tone", "enum": list(TONES)},
            "facts": {"title": "Facts for one message", "x-multiline": True,
                      "description": "e.g. {{ $json }} or a text. Leave empty to write one draft per row of a list."},
            "rows": {"title": "List (one draft per row, optional)", "description": "e.g. {{ $node[\"Overdue\"].json.rows }}"},
            "contact_field": {"type": "string", "title": "Check consent on column (optional)",
                              "description": "e.g. phone - recipients who opted out (or, for marketing, never "
                                             "consented) get no draft"},
            "purpose": {"type": "string", "title": "Purpose", "enum": ["service", "marketing"],
                        "description": "marketing needs recorded consent; service is allowed unless opted out"},
            "sender": {"type": "string", "title": "Sign off as", "description": "e.g. Accounts team, Brightline Logistics"},
            "model": {"type": "string", "minLength": 1},
            "base_url": {"type": "string", "minLength": 1},
            "credential_id": {"type": "integer"},
        }},
    ),
    # ----- everyday data building blocks (exact, no AI) - see data_blocks.py ----
    NodeTypeSpec(
        "clean_table", "Clean & organise data", "data",
        "Filter, sort, remove duplicates, remove listed rows, keep/rename columns and fix formats (dates, Indian phone "
        "numbers, GSTIN with check digit, PAN, email). Works on a copy of the rows - never changes a database.",
        parameters={"type": "object", "required": ["steps"], "properties": {
            "rows": {"title": "Rows", "description": "Leave empty to use the previous block's rows, or e.g. "
                                                      "{{ $node[\"Find customers\"].json.rows }}"},
            "steps": {"type": "array", "title": "Steps (in order)", "items": {"type": "object"},
                      "description": 'e.g. [{"op": "filter", "conditions": [{"field": "city", "op": "equals", "value": '
                                     '"Pune"}]}, {"op": "sort", "by": "amount", "order": "desc"}] - steps: filter '
                                     '(conditions), remove_rows (field + values), sort (by, order), dedupe (by), select '
                                     '(fields), rename (map), format (field, as), limit (n)'},
            "today": {"type": "string", "title": "Today (optional)", "description": "YYYY-MM-DD for 'older than N days'"},
            "timezone": {"type": "string", "title": "Time zone",
                         "description": "e.g. America/New_York - for 'today' (default Asia/Kolkata)"},
        }},
    ),
    NodeTypeSpec(
        "reconcile", "Match & reconcile", "data",
        "Compares two lists by a key (and optionally an amount): matched, amount differences, only in A, only in B, "
        "duplicates. Typed references are matched loosely (INV-7O1O = INV7010). E.g. payments vs invoices, bank vs books.",
        parameters={"type": "object", "required": ["left_rows", "right_rows", "left_key"], "properties": {
            "left_rows": {"title": "List A rows", "description": 'e.g. {{ $node["Bank statement"].json.rows }}'},
            "right_rows": {"title": "List B rows", "description": 'e.g. {{ $node["Books"].json.rows }}'},
            "left_name": {"type": "string", "title": "Name of list A", "description": "e.g. bank"},
            "right_name": {"type": "string", "title": "Name of list B", "description": "e.g. books"},
            "left_key": {"type": "string", "title": "Match on (column in A)", "minLength": 1},
            "right_key": {"type": "string", "title": "Match on (column in B)", "description": "Leave empty if the same name"},
            "left_amount": {"type": "string", "title": "Amount column in A (optional)"},
            "right_amount": {"type": "string", "title": "Amount column in B (optional)"},
            "tolerance": {"type": "number", "minimum": 0, "title": "Allowed amount difference", "description": "e.g. 1 for rounding"},
            "loose": {"type": "boolean", "title": "Loose matching of references (default on)"},
        }},
    ),
    NodeTypeSpec(
        "check_rules", "Check against rules", "data",
        "Checks every row against a list of rules (limits, policies, deadlines) and lists the violations with severity. "
        "Combine with a Schedule trigger and IF (violation_count > 0) for alerts.",
        parameters={"type": "object", "required": ["rules"], "properties": {
            "rows": {"title": "Rows", "description": "Leave empty to use the previous block's rows"},
            "rules": {"type": "array", "title": "Rules", "items": {"type": "object"},
                      "description": '[{"name": "Refund above limit", "conditions": [{"field": "amount", "op": "gt", '
                                     '"value": 5000}], "severity": "high", "message": "Needs CFO approval"}]'},
            "id_field": {"type": "string", "title": "Record id column", "description": "Shown with each violation"},
            "today": {"type": "string", "title": "Today (optional)", "description": "YYYY-MM-DD for 'older than N days'"},
            "timezone": {"type": "string", "title": "Time zone",
                         "description": "e.g. America/New_York - for 'today' (default Asia/Kolkata)"},
        }},
    ),
    NodeTypeSpec(
        "schedule", "Schedule & book", "data",
        "Exact calendar maths (no AI). Find free slots: free slots of a given length per person/resource from existing "
        "bookings, working hours (default Mon-Sat 09:00-18:00), breaks, holidays and a buffer, in the block's time zone "
        "(default Asia/Kolkata; e.g. America/New_York - daylight saving handled). Plan bookings: fits "
        "a list of requests (duration, earliest start, deadline) without overlaps. It only PROPOSES - nothing is booked.",
        parameters={"type": "object", "required": ["action"], "properties": {
            "action": {"type": "string", "title": "What to do", "enum": ["find_slots", "plan_bookings"],
                     "x-enum-labels": {"find_slots": "Find free slots", "plan_bookings": "Plan bookings for requests"}},
            "busy_rows": {"title": "Existing bookings", "description": 'e.g. {{ $node["Appointments"].json.rows }}'},
            "start_field": {"type": "string", "title": "Booking start column", "description": "default: start"},
            "end_field": {"type": "string", "title": "Booking end column", "description": "default: end"},
            "resource_field": {"type": "string", "title": "Person/resource column", "description": "e.g. doctor, technician"},
            "resources": {"type": "array", "items": {"type": "string"}, "title": "People/resources",
                          "description": 'e.g. ["Asha", "Ravi"] or ["Room 1", "Van 2"] - leave empty to use the ones in the bookings'},
            "duration_minutes": {"type": "integer", "minimum": 5, "maximum": 1440, "title": "Length (minutes)"},
            "timezone": {"type": "string", "title": "Time zone",
                         "description": "e.g. America/New_York, Europe/London (default Asia/Kolkata)"},
            "from": {"type": "string", "title": "From date", "description": "YYYY-MM-DD (default today)"},
            "days": {"type": "integer", "minimum": 1, "maximum": 92, "title": "How many days"},
            "working_hours": {"type": "object", "title": "Working hours",
                              "description": '{"mon": [["09:00", "18:00"]], ... "sat": [["09:00", "14:00"]]} - days not '
                                             'listed are closed'},
            "breaks": {"type": "array", "title": "Daily breaks", "description": '[["13:00", "14:00"]]'},
            "holidays": {"type": "array", "items": {"type": "string"}, "title": "Holidays", "description": '["2026-11-08"]'},
            "buffer_minutes": {"type": "integer", "minimum": 0, "maximum": 240, "title": "Gap between bookings (min)"},
            "step_minutes": {"type": "integer", "minimum": 5, "maximum": 240, "title": "Slot start every (min)"},
            "max_slots": {"type": "integer", "minimum": 1, "maximum": 500, "title": "Most slots to list"},
            "not_before": {"type": "string", "title": "Not before", "description": "e.g. {{ $now }} - no slots in the past"},
            "requests": {"title": "Requests to schedule", "x-actions": ["plan_bookings"],
                         "description": 'e.g. {{ $node["Visits"].json.rows }}'},
            "id_field": {"type": "string", "title": "Request id column", "x-actions": ["plan_bookings"]},
            "duration_field": {"type": "string", "title": "Request length column (minutes)", "x-actions": ["plan_bookings"]},
            "earliest_field": {"type": "string", "title": "Earliest start column", "x-actions": ["plan_bookings"]},
            "deadline_field": {"type": "string", "title": "Deadline column", "x-actions": ["plan_bookings"]},
            "resource_field_in_request": {"type": "string", "title": "Required person/resource column",
                                          "x-actions": ["plan_bookings"]},
        }},
    ),
    NodeTypeSpec(
        "fhir", "Health records (FHIR)", "data",
        "Reads from any EHR or health system that speaks FHIR R4 (Epic, Oracle Health/Cerner, eClinicalWorks, athenahealth, "
        "HAPI ...) - READ ONLY. Search records (e.g. this week's lab results), read one record, or everything about "
        "one patient. Results come back as plain rows (name, date_of_birth, test_name, value, unit, flag ...) for the "
        "other blocks. The server and its sign-in (SMART backend, token or basic) are a saved key; every read is in "
        "the audit log and the data counts as sensitive.",
        parameters={"type": "object", "required": ["credential_id", "action"], "properties": {
            "credential_id": {"type": "integer", "title": "FHIR server (saved key)"},
            "action": {"type": "string", "title": "What to do",
                       "enum": ["search", "read", "patient_everything", "capabilities"],
                       "x-enum-labels": {"search": "Search records", "read": "Read one record",
                                         "patient_everything": "Everything about one patient",
                                         "capabilities": "What this server offers (test)"}},
            "resource_type": {"type": "string", "title": "Record type", "x-actions": ["search", "read"],
                              "description": "Patient, Observation (lab results, vitals), Condition, MedicationRequest, "
                                             "Encounter, Appointment, ServiceRequest (orders), DiagnosticReport ..."},
            "id": {"type": "string", "title": "Record id", "x-actions": ["read", "patient_everything"]},
            "params": {"type": "object", "title": "Search filters", "x-actions": ["search"],
                       "description": '{"patient": "123", "category": "laboratory", "date": "ge2026-11-01"}'},
            "max_results": {"type": "integer", "minimum": 1, "maximum": 1000, "title": "Most records",
                            "x-actions": ["search", "patient_everything"]},
            "include_raw": {"type": "boolean", "title": "Also return the full FHIR records",
                            "description": "not when the server key has masking"},
        }},
    ),
    NodeTypeSpec(
        "read_document", "Read document", "ai",
        "Reads a PDF, Word file, scan, photo or fax (TIFF) and returns its text - scanned/faxed pages are read by an "
        "AI model that can see images. 'Pull out fields' then fills the fields you list (invoice number, supplier, total, "
        "a customer's name and date of birth ...); every value must quote the document, values that don't are flagged "
        "for a person to check.",
        parameters={"type": "object", "required": ["file"], "properties": {
            "file": {"title": "File", "description": 'e.g. {{ $json.file }} from an upload/email, or a file id from the Files page'},
            "action": {"type": "string", "title": "What to do", "enum": ["text", "extract"],
                       "x-enum-labels": {"text": "Get the text", "extract": "Pull out fields"}},
            "fields": {"title": "Fields to pull out", "x-actions": ["extract"],
                       "description": '["invoice_number", {"name": "total", "description": "amount due incl. tax"}, "supplier"]'},
            "instructions": {"type": "string", "title": "Extra instructions", "x-multiline": True, "x-actions": ["extract"],
                             "description": "e.g. Dates are US style (MM/DD/YYYY). The referring doctor is in the letterhead."},
            "ocr": {"type": "string", "title": "Read scanned pages", "enum": ["auto", "always", "off"],
                    "x-enum-labels": {"auto": "Only pages without text (scans, faxes)", "always": "Every page",
                                      "off": "Never (text only, no AI)"}},
            "sensitive_data": {"type": "boolean", "title": "Contains sensitive data",
                               "description": "personal, health or financial data: then only AI keys marked with a data "
                                              "agreement (e.g. HIPAA BAA, GDPR DPA) can be used in this workflow"},
            "model": {"type": "string", "title": "AI model", "description": "for scanned pages it must accept images"},
            "vision_model": {"type": "string", "title": "AI model for scanned pages (optional)",
                             "description": "if different, e.g. a vision model"},
            "base_url": {"type": "string", "minLength": 1},
            "credential_id": {"type": "integer"},
        }},
    ),
    NodeTypeSpec(
        "consent", "Consent & opt-out", "data",
        "Keeps messages within what people agreed to. 'Check': splits a list into who may be contacted on a channel and "
        "who may not (opted out, or no consent for marketing) - with the reason. 'Record': saves opt-outs / consents. "
        "'Record replies': finds STOP / UNSUBSCRIBE / START replies in incoming messages and saves them. The list keeps "
        "no raw emails or phone numbers.",
        parameters={"type": "object", "required": ["action"], "properties": {
            "action": {"type": "string", "title": "What to do", "enum": ["check", "record", "record_replies"],
                       "x-enum-labels": {"check": "Check who may be contacted", "record": "Record opt-out / consent",
                                         "record_replies": "Record STOP / START replies"}},
            "rows": {"title": "People (list)", "description": "empty = the previous block's rows"},
            "contact_field": {"type": "string", "title": "Email / phone column", "description": "e.g. phone or email"},
            "contacts": {"type": "array", "items": {"type": "string"}, "title": "Contacts (instead of a list)"},
            "channel": {"type": "string", "title": "Channel", "enum": list(CONSENT_CHANNELS)},
            "purpose": {"type": "string", "title": "Purpose", "enum": list(CONSENT_PURPOSES),
                        "x-enum-labels": {"any": "Any", "service": "Service (reminders, updates)", "marketing": "Marketing"}},
            "mode": {"type": "string", "title": "Rule", "enum": list(CONSENT_MODES), "x-actions": ["check"],
                     "x-enum-labels": {"opt_out_only": "Allowed unless opted out (service messages)",
                                       "require_consent": "Only with recorded consent (marketing)"}},
            "status": {"type": "string", "title": "Record as", "enum": ["opted_out", "consented"], "x-actions": ["record"]},
            "message_field": {"type": "string", "title": "Message text column", "x-actions": ["record_replies"],
                              "description": "e.g. body - the reply people sent"},
        }},
    ),
    NodeTypeSpec(
        "summarise", "Summarise with sources", "ai",
        "A short summary of records (database rows, documents, health records, tickets, contracts ...) where every "
        "statement cites the records it comes from and says whether it is a fact or the AI's inference. The citations "
        "are checked without AI - cited records must exist and numbers must appear in them; anything that fails is "
        "flagged for a person. Also lists gaps and records that disagree.",
        parameters={"type": "object", "required": ["focus", "model", "credential_id"], "properties": {
            "focus": {"type": "string", "title": "Summarise for", "x-multiline": True, "minLength": 1,
                      "description": "e.g. Payment behaviour of this customer this year / Points relevant to today's visit"},
            "records": {"title": "Records", "description": 'e.g. {{ $node["History"].json.rows }} - empty = previous block'},
            "id_field": {"type": "string", "title": "Record id column", "description": "default: id"},
            "max_statements": {"type": "integer", "minimum": 1, "maximum": 40, "title": "Most statements"},
            "instructions": {"type": "string", "title": "Extra instructions", "x-multiline": True},
            "sensitive_data": {"type": "boolean", "title": "Contains sensitive data",
                               "description": "personal, health or financial data: only AI keys with a data agreement"},
            "model": {"type": "string", "minLength": 1},
            "base_url": {"type": "string", "minLength": 1},
            "credential_id": {"type": "integer"},
        }},
    ),
    NodeTypeSpec(
        "update_records", "Update records", "data",
        "Changes records in your company database - only tables and columns the owner made writable, never deletes. "
        "'Preview' shows current vs new values and changes nothing; put a Human Approval block after it, then this "
        "block again with 'Apply' (it refuses if the records changed since the preview). Every change is kept in the "
        "change history.",
        parameters={"type": "object", "required": ["data_source_id", "action", "operation", "table"], "properties": {
            "data_source_id": {"type": "integer", "title": "Database"},
            "action": {"type": "string", "title": "Step", "enum": ["preview", "apply"],
                       "x-enum-labels": {"preview": "Preview (changes nothing)", "apply": "Apply (after approval)"}},
            "operation": {"type": "string", "title": "Change", "enum": ["update", "insert"],
                          "x-enum-labels": {"update": "Update existing records", "insert": "Add new records"}},
            "table": {"type": "string", "title": "Table", "description": "one of the writable tables"},
            "rows": {"title": "Records", "description": 'e.g. [{"id": 1042, "status": "paid"}] or {{ $node["Matched"].json.rows }}'
                                                       " - for updates include the key column"},
            "expected": {"title": "Approved preview (Apply)", "x-actions": ["apply"],
                         "description": 'e.g. {{ $node["Preview changes"].json }} - refuses if the records changed since'},
        }},
    ),
    NodeTypeSpec(
        "create_task", "Create task", "data",
        "Adds follow-ups to the team's Tasks inbox - one task, or one per row of a list (e.g. each overdue invoice or "
        "failed check). Use {column} in the texts to fill in each row's values. A dedupe key such as "
        "invoice:{id} stops a daily workflow from adding the same open task again. Also works as an agent tool.",
        parameters={"type": "object", "required": ["title"], "properties": {
            "title": {"type": "string", "title": "Task", "minLength": 1,
                      "description": "e.g. Chase invoice {invoice_no} for {customer}"},
            "details": {"type": "string", "title": "Details", "x-multiline": True,
                        "description": "e.g. Value {value} {unit}, resulted {resulted_at}"},
            "rows": {"title": "List (one task per row, optional)",
                     "description": 'e.g. {{ $node["Critical results"].json.rows }} - leave empty for one task'},
            "priority": {"type": "string", "title": "Priority", "enum": ["urgent", "high", "normal", "low"]},
            "priority_field": {"type": "string", "title": "Priority column (optional)",
                               "description": "a column holding urgent/high/normal/low per row"},
            "assignee": {"type": "string", "title": "For whom", "description": "a person or role, e.g. {owner} or Accounts team"},
            "due_in_days": {"type": "number", "minimum": 0, "maximum": 365, "title": "Due in (days)"},
            "dedupe_key": {"type": "string", "title": "Dedupe key", "description": "e.g. invoice:{id}"},
        }},
    ),
    # ----- flow control ---------------------------------------------------
    NodeTypeSpec(
        "if", "IF", "flow", "Routes data to the 'true' or 'false' output based on a condition.",
        parameters={"type": "object", "required": ["condition"], "properties": {"condition": {}}},
        outputs=("true", "false"),
    ),
    NodeTypeSpec(
        "switch", "Switch", "flow",
        "Routes data to the first matching case output (case id), or 'default'.",
        parameters={"type": "object", "required": ["cases"], "properties": {
            "cases": {"type": "array", "items": {"type": "object", "required": ["id", "condition"],
                                                  "properties": {"id": _STR, "condition": {}}}},
        }},
        outputs=("default",),  # case ids are dynamic outputs
    ),
    NodeTypeSpec(
        "merge", "Merge", "flow", "Combines outputs from several branches.",
        parameters={"type": "object", "properties": {
            "mode": {"type": "string", "enum": ["append", "combine_by_key", "wait_for_all", "first"]},
            "key": _STR,
        }},
    ),
    NodeTypeSpec(
        "wait", "Wait", "flow", "Pauses the run for a duration (durable timer).",
        parameters={"type": "object", "required": ["seconds"], "properties": {
            "seconds": {"type": "number", "minimum": 0, "maximum": 31_536_000},
        }},
        runs_in="workflow",
    ),
    NodeTypeSpec(
        "approval", "Human Approval", "flow",
        "Pauses the run until a person approves or rejects it.",
        parameters={"type": "object", "properties": {
            "message": _STR,
            "timeout_seconds": {"type": "number", "minimum": 1},
        }},
        outputs=("approved", "rejected"),
        runs_in="workflow",
    ),
]


def agent_depth(config: dict[str, Any]) -> int:
    """1 for an agent with no sub-agents, 2 if it delegates to one, ..."""
    subs = [t["node"].get("config") or {} for t in config.get("tools") or []
            if isinstance(t, dict) and isinstance(t.get("node"), dict) and t["node"].get("type") == "agent"]
    return 1 + max((agent_depth(sub) for sub in subs), default=0)


def validate_agent_config(config: dict[str, Any]) -> list[str]:
    """Tool names must be unique and API-safe; each tool's node config must be valid
    (recursively for sub-agents); agent nesting may not exceed MAX_AGENT_DEPTH."""
    errors: list[str] = []
    depth = agent_depth(config)
    if depth > MAX_AGENT_DEPTH:
        return [f"Agents are nested {depth} levels deep; the maximum is {MAX_AGENT_DEPTH}."]
    seen: set[str] = set()
    for index, tool in enumerate(config.get("tools") or []):
        name = tool.get("name", "")
        if not _TOOL_NAME.match(name):
            errors.append(f"tools[{index}].name must use only letters, digits, _ or - (max 64).")
        if name in seen:
            errors.append(f"Duplicate tool name '{name}'.")
        seen.add(name)
        node = tool.get("node") or {}
        node_type = str(node.get("type", ""))
        if is_connector(node_type):
            problems = tool_config_errors(get_connector(node_type), node.get("config") or {},
                                          bool(config.get("allow_writes")))
        elif node_type == "database":
            # the AI writes the SQL / picks the table; you fix which database and which action
            db_config = node.get("config") or {}
            problems = [] if db_config.get("data_source_id") else ["pick the company database (data_source_id)."]
            if db_config.get("action") not in DATABASE_ACTIONS:
                problems.append(f"action must be one of {list(DATABASE_ACTIONS)}.")
            elif is_ai_sql_tool("database", db_config):   # AI agents never write queries
                problems.append(NO_AI_SQL_MESSAGE)
        elif node_type == "knowledge":
            # you fix which knowledge base; the AI writes the question
            problems = _knowledge_base_problems(node.get("config") or {})
        elif node_type == "objects":
            # you fix which object types; the AI writes the request
            problems = validate_objects_config(node.get("config") or {})
        elif node_type == "mcp":
            # you fix which saved MCP server (and optionally which of its tools); only read-only tools are offered
            problems = validate_mcp_tool_config(node.get("config") or {})
        elif node_type == "fhir":
            # you fix the server (and maybe the action / record type); the AI fills the rest
            fhir_config = node.get("config") or {}
            problems = [] if fhir_config.get("credential_id") else ["pick the FHIR server (credential_id)."]
            problems += validate_fhir_config({**fhir_config, "_tool": True})
        elif node_type == "consent":
            problems = [] if (node.get("config") or {}).get("action") in (None, "", "check") else [
                "as an agent tool, Consent & opt-out can only check (recording stays with people / workflows)."]
        elif node_type == "create_task":
            # the AI writes the task; fixed fields (e.g. assignee, priority) you set win over the AI's
            fixed = node.get("config") or {}
            problems = ([f"priority must be one of urgent, high, normal, low."]
                        if fixed.get("priority") not in (None, "", "urgent", "high", "normal", "low") else [])
        elif node_type in AGENT_TOOL_NODE_TYPES:
            problems = validate_node_config(node_type, node.get("config") or {})
            if not str(tool.get("description") or "").strip():
                problems.append("description is required (tell the AI when to use this tool).")
        else:
            problems = [f"'{node_type}' can't be used as a tool."]
        errors.extend(f"tools[{index}] ({name}): {e}" for e in problems)
    return errors


def validate_database_config(config: dict[str, Any]) -> list[str]:
    """A 'Company database' block placed in a workflow (not as a tool) needs its SQL / table filled in."""
    if config.get("action") == "query" and not str(config.get("sql") or "").strip():
        return ["sql is required for 'Run a query' (e.g. SELECT * FROM customers LIMIT 10)."]
    if config.get("action") == "describe_table" and not str(config.get("table") or "").strip():
        return ["table is required for 'Describe a table'."]
    return []


_STEP_OPS = ("filter", "remove_rows", "sort", "dedupe", "select", "rename", "format", "limit")


def _condition_errors(where: str, conditions: Any) -> list[str]:
    if not isinstance(conditions, list) or not conditions:
        return [f"{where}: needs conditions like [{{\"field\": \"amount\", \"op\": \"gt\", \"value\": 5000}}]."]
    errors = []
    for c in conditions:
        if not isinstance(c, dict) or not c.get("field"):
            errors.append(f"{where}: every condition needs a field.")
        elif c.get("op", "equals") not in OPERATORS:
            errors.append(f"{where}: unknown operator '{c.get('op')}' (use {', '.join(OPERATORS)}).")
    return errors


def validate_clean_table_config(config: dict[str, Any]) -> list[str]:
    """Catches mistakes in 'Clean & organise data' steps when the workflow is saved."""
    errors: list[str] = []
    steps = config.get("steps")
    if isinstance(steps, str):  # an expression - checked when it runs
        return errors
    for number, step in enumerate(steps or [], 1):
        op = step.get("op") if isinstance(step, dict) else None
        if op not in _STEP_OPS:
            errors.append(f"Step {number}: op must be one of {', '.join(_STEP_OPS)}.")
        elif op == "filter":
            errors += _condition_errors(f"Step {number} (filter)", step.get("conditions"))
        elif op == "format" and step.get("as") not in FORMATS:
            errors.append(f"Step {number} (format): 'as' must be one of {', '.join(FORMATS)}.")
        elif op in ("sort", "dedupe") and not step.get("by"):
            errors.append(f"Step {number} ({op}): say which column(s) in 'by'.")
        elif op == "remove_rows" and not step.get("field"):
            errors.append(f"Step {number} (remove_rows): needs a field and values (or conditions).")
    return errors


def validate_rules_config(config: dict[str, Any]) -> list[str]:
    rules = config.get("rules")
    if isinstance(rules, str):
        return []
    errors: list[str] = []
    for index, rule in enumerate(rules or [], 1):
        if not isinstance(rule, dict):
            errors.append(f"Rule {index} must be an object.")
            continue
        name = rule.get("name") or f"rule {index}"
        if rule.get("severity", "medium") not in SEVERITIES:
            errors.append(f"{name}: severity must be one of {', '.join(SEVERITIES)}.")
        errors += _condition_errors(name, rule.get("conditions") or ([rule] if rule.get("field") else []))
    return errors


def validate_classify_config(config: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(config.get("categories"), str):  # an expression is checked when it runs
        try:
            normalise_categories(config.get("categories"))
        except ValueError as error:
            errors.append(str(error))
    if not config.get("text") and not config.get("rows"):
        errors.append("Say what to classify: a text (e.g. {{ $trigger.message }}) or a list of rows.")
    return errors


def validate_route_agent_config(config: dict[str, Any]) -> list[str]:
    tags = config.get("tags")
    if tags not in (None, "", []) and not isinstance(tags, str) and not (
            isinstance(tags, list) and all(isinstance(t, str) and t.strip() for t in tags)):
        return ['Tags must be a list of words, e.g. ["clinic"].']
    return []


def validate_schedule_config(config: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    hours = config.get("working_hours")
    if isinstance(hours, dict):
        unknown = sorted(set(hours) - set(DAYS))
        if unknown:
            errors.append(f"working_hours days must be {', '.join(DAYS)} (got {', '.join(unknown)}).")
    if config.get("action") == "plan_bookings" and not config.get("requests"):
        errors.append("Plan bookings needs the requests to schedule (e.g. a list of visits).")
    return errors


def validate_fhir_config(config: dict[str, Any]) -> list[str]:
    """Checks fixed values only - {{ expressions }} are checked when the block runs."""
    errors: list[str] = []
    action = config.get("action") or "search"
    checks = [("resource_type", check_resource_type, action in ("search", "read")),
              ("id", check_id, action in ("read", "patient_everything")),
              ("params", check_params, action == "search")]
    for name, check, needed in checks:
        value = config.get(name)
        if not needed or (isinstance(value, str) and "{{" in value):
            continue
        if value in (None, "") and name != "params":
            if not config.get("_tool"):  # as an agent tool the AI fills it
                errors.append(f"{name} is needed for this action.")
            continue
        try:
            check(value)
        except ValueError as error:
            errors.append(str(error))
    return errors


def _knowledge_base_problems(config: dict[str, Any]) -> list[str]:
    """The knowledge base is fixed when you build (a number, never an expression): the sensitive-data check
    reads it before the run starts, so a value worked out at run time could slip a sensitive one past it."""
    value = config.get("knowledge_base_id")
    if value is None or value == "":
        return ["pick the knowledge base (knowledge_base_id)."]
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        return ["knowledge_base_id must be a knowledge base picked from the list (its number), not an expression."]
    return []


_TYPE_NAME = re.compile(r"^[a-z][a-z0-9_]{0,62}$")


def validate_objects_config(config: dict[str, Any]) -> list[str]:
    """The object types are fixed when you build (names, never expressions): the sensitive-data check reads them
    before the run starts."""
    types = config.get("types")
    if not isinstance(types, list) or not types:
        return ["pick the object types this block may read (types), e.g. [\"patient\", \"referral\"]."]
    bad = [t for t in types if not isinstance(t, str) or not _TYPE_NAME.match(t)]
    if bad:
        return [f"types must be object type names from the Ontology page, not expressions: {bad[0]!r}."]
    return []


def validate_knowledge_config(config: dict[str, Any]) -> list[str]:
    return _knowledge_base_problems(config)


def validate_read_document_config(config: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    fields = config.get("fields")
    if config.get("action") == "extract":
        if not (config.get("model") and config.get("credential_id")):
            errors.append("Pulling out fields needs an AI model and its saved key.")
        if not isinstance(fields, str) or "{{" not in fields:
            try:
                normalise_fields(fields)
            except ValueError as error:
                errors.append(str(error))
    return errors


def _with_timezone_check(validator):
    """Adds 'is the time zone a real one?' to a block's validator (expressions are checked when they run)."""
    def check(config: dict[str, Any]) -> list[str]:
        name = config.get("timezone")
        errors = [] if not name or "{{" in str(name) or is_timezone(str(name)) else [
            f"'{name}' is not a time zone - use a name like America/New_York or Asia/Kolkata."]
        return errors + validator(config)
    return check


def register_builtin_nodes() -> None:
    for spec in BUILTIN_SPECS:
        register_node_type(spec, replace=True)
    register_config_validator("database", validate_database_config)
    register_config_validator("clean_table", _with_timezone_check(validate_clean_table_config))
    register_config_validator("check_rules", _with_timezone_check(validate_rules_config))
    register_config_validator("classify", validate_classify_config)
    register_config_validator("route_agent", validate_route_agent_config)
    register_config_validator("schedule", _with_timezone_check(validate_schedule_config))
    register_config_validator("read_document", validate_read_document_config)
    register_config_validator("fhir", validate_fhir_config)
    register_config_validator("agent", validate_agent_config)
    register_config_validator("knowledge", validate_knowledge_config)
    register_config_validator("objects", validate_objects_config)
