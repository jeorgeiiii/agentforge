# Triggers & Run Starting

> 35 nodes · cohesion 0.13

## Key Concepts

- **triggers.py** (40 connections) — `Hephaestus/apps/api/app/services/triggers.py`
- **start_run()** (21 connections) — `Hephaestus/apps/api/app/services/runs.py`
- **get_temporal_client()** (18 connections) — `Hephaestus/apps/api/app/services/runs.py`
- **TriggerRecord** (17 connections) — `Hephaestus/apps/api/app/models.py`
- **deactivate_graph_triggers()** (12 connections) — `Hephaestus/apps/api/app/services/triggers.py`
- **sync_triggers_for_graph()** (11 connections) — `Hephaestus/apps/api/app/services/triggers.py`
- **delete_schedule_for_graph()** (10 connections) — `Hephaestus/apps/api/app/services/triggers.py`
- **handle_incoming_webhook()** (10 connections) — `Hephaestus/apps/api/app/services/triggers.py`
- **handle_schedule_fire()** (10 connections) — `Hephaestus/apps/api/app/services/triggers.py`
- **Session** (10 connections)
- **wait_for_run_result()** (9 connections) — `Hephaestus/apps/api/app/services/runs.py`
- **create_schedule_for_graph()** (8 connections) — `Hephaestus/apps/api/app/services/triggers.py`
- **create_webhook_for_graph()** (8 connections) — `Hephaestus/apps/api/app/services/triggers.py`
- **handle_chat_message()** (8 connections) — `Hephaestus/apps/api/app/services/triggers.py`
- **activate_graph_triggers()** (7 connections) — `Hephaestus/apps/api/app/services/triggers.py`
- **_active_trigger()** (7 connections) — `Hephaestus/apps/api/app/services/triggers.py`
- **respond_to_webhook()** (7 connections) — `Hephaestus/apps/api/app/services/triggers.py`
- **list_triggers_for_graph()** (5 connections) — `Hephaestus/apps/api/app/services/triggers.py`
- **Any** (5 connections)
- **webhook_url()** (4 connections) — `Hephaestus/apps/api/app/services/triggers.py`
- **_schedule_id()** (3 connections) — `Hephaestus/apps/api/app/services/triggers.py`
- **temporalio_service** (2 connections)
- **Client** (1 connections)
- **Block until the workflow finishes (used by synchronous webhooks and chat).** (1 connections) — `Hephaestus/apps/api/app/services/runs.py`
- **Create a run row and start the Temporal workflow. Returns immediately.** (1 connections) — `Hephaestus/apps/api/app/services/runs.py`
- *... and 10 more nodes in this community*

## Relationships

- [Fleet & Run Access](Fleet_&_Run_Access.md) (34 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (11 shared connections)
- [Graph Routes](Graph_Routes.md) (9 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (6 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (4 shared connections)
- [Database Models](Database_Models.md) (3 shared connections)
- [Chat Webhook Handlers](Chat_Webhook_Handlers.md) (3 shared connections)
- [App Data Validation](App_Data_Validation.md) (2 shared connections)
- [Observability & Tracing](Observability_&_Tracing.md) (2 shared connections)
- [Auto-Generated Test Suites](Auto-Generated_Test_Suites.md) (2 shared connections)
- [Auth Sessions & Tokens](Auth_Sessions_&_Tokens.md) (2 shared connections)
- [Internal Worker API](Internal_Worker_API.md) (2 shared connections)

## Source Files

- `Hephaestus/apps/api/app/models.py`
- `Hephaestus/apps/api/app/services/runs.py`
- `Hephaestus/apps/api/app/services/triggers.py`

## Audit Trail

- EXTRACTED: 139 (83%)
- INFERRED: 29 (17%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*