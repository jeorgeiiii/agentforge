# Fleet & Run Access

> 64 nodes · cohesion 0.08

## Key Concepts

- **GraphRecord** (130 connections) — `Hephaestus/apps/api/app/models.py`
- **RunRecord** (123 connections) — `Hephaestus/apps/api/app/models.py`
- **NotFound** (84 connections) — `Hephaestus/apps/api/app/services/common.py`
- **services/runs.py** (62 connections) — `Hephaestus/apps/api/app/services/runs.py`
- **services/fleet.py** (38 connections) — `Hephaestus/apps/api/app/services/fleet.py`
- **can_user_edit_graph()** (19 connections) — `Hephaestus/apps/api/app/services/authz.py`
- **prepare_run()** (18 connections) — `Hephaestus/apps/api/app/services/runs.py`
- **fleet()** (13 connections) — `Hephaestus/apps/api/app/services/fleet.py`
- **Session** (12 connections)
- **Session** (12 connections)
- **pause_graph()** (10 connections) — `Hephaestus/apps/api/app/services/fleet.py`
- **get_run_status()** (10 connections) — `Hephaestus/apps/api/app/services/runs.py`
- **_ir_for()** (10 connections) — `Hephaestus/apps/api/app/services/runs.py`
- **release_connection()** (10 connections) — `Hephaestus/apps/api/app/services/runs.py`
- **resume_run_with_signal()** (10 connections) — `Hephaestus/apps/api/app/services/runs.py`
- **_saved_definition()** (9 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **pause_workspace()** (9 connections) — `Hephaestus/apps/api/app/services/fleet.py`
- **cancel_run()** (9 connections) — `Hephaestus/apps/api/app/services/runs.py`
- **checkpoint_state()** (9 connections) — `Hephaestus/apps/api/app/services/runs.py`
- **reconcile_stale_runs()** (9 connections) — `Hephaestus/apps/api/app/services/runs.py`
- **check_write_is_a_workflow_step()** (8 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **check_not_paused()** (8 connections) — `Hephaestus/apps/api/app/services/fleet.py`
- **resume_graph()** (8 connections) — `Hephaestus/apps/api/app/services/fleet.py`
- **runs_across_agents()** (8 connections) — `Hephaestus/apps/api/app/services/fleet.py`
- **_stop_active_runs()** (8 connections) — `Hephaestus/apps/api/app/services/fleet.py`
- *... and 39 more nodes in this community*

## Relationships

- [Triggers & Run Starting](Triggers_&_Run_Starting.md) (34 shared connections)
- [Graph Versions & Sharing](Graph_Versions_&_Sharing.md) (32 shared connections)
- [Workspace Authorization](Workspace_Authorization.md) (30 shared connections)
- [Run Routes](Run_Routes.md) (20 shared connections)
- [Workspace Usage & Limits](Workspace_Usage_&_Limits.md) (17 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (15 shared connections)
- [Observability & Tracing](Observability_&_Tracing.md) (14 shared connections)
- [Core API Tests](Core_API_Tests.md) (13 shared connections)
- [App Data Validation](App_Data_Validation.md) (13 shared connections)
- [Tasks & Follow-ups](Tasks_&_Follow-ups.md) (12 shared connections)
- [Quota & Retention Tests](Quota_&_Retention_Tests.md) (12 shared connections)
- [Company Database Connections](Company_Database_Connections.md) (11 shared connections)

## Source Files

- `Hephaestus/apps/api/app/models.py`
- `Hephaestus/apps/api/app/services/authz.py`
- `Hephaestus/apps/api/app/services/common.py`
- `Hephaestus/apps/api/app/services/consent.py`
- `Hephaestus/apps/api/app/services/data_sources.py`
- `Hephaestus/apps/api/app/services/fleet.py`
- `Hephaestus/apps/api/app/services/observability.py`
- `Hephaestus/apps/api/app/services/runs.py`
- `Hephaestus/apps/api/app/utils.py`
- `Hephaestus/apps/api/tests/test_api.py`
- `Hephaestus/apps/api/tests/test_data_sources.py`
- `Hephaestus/apps/api/tests/test_objects.py`

## Audit Trail

- EXTRACTED: 489 (79%)
- INFERRED: 131 (21%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*