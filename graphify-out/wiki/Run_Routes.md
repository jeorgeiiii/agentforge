# Run Routes

> 48 nodes · cohesion 0.10

## Key Concepts

- **routes/runs.py** (43 connections) — `Hephaestus/apps/api/app/routes/runs.py`
- **events.py** (25 connections) — `Hephaestus/apps/api/app/services/events.py`
- **get_run()** (19 connections) — `Hephaestus/apps/api/app/services/runs.py`
- **Session** (15 connections)
- **ingest_events()** (12 connections) — `Hephaestus/apps/api/app/services/events.py`
- **get** (9 connections)
- **approve()** (8 connections) — `Hephaestus/apps/api/app/routes/runs.py`
- **_audit()** (8 connections) — `Hephaestus/apps/api/app/routes/runs.py`
- **_event_stream()** (8 connections) — `Hephaestus/apps/api/app/routes/runs.py`
- **list_runs()** (8 connections) — `Hephaestus/apps/api/app/routes/runs.py`
- **retry_run()** (8 connections) — `Hephaestus/apps/api/app/routes/runs.py`
- **start_run()** (8 connections) — `Hephaestus/apps/api/app/routes/runs.py`
- **stream_run_events()** (8 connections) — `Hephaestus/apps/api/app/routes/runs.py`
- **run_cost()** (8 connections) — `Hephaestus/apps/api/app/services/events.py`
- **cancel_run()** (7 connections) — `Hephaestus/apps/api/app/routes/runs.py`
- **get_run_events()** (7 connections) — `Hephaestus/apps/api/app/routes/runs.py`
- **Request** (7 connections)
- **mask_secret_values()** (7 connections) — `Hephaestus/apps/api/app/services/audit.py`
- **export_run_trace()** (6 connections) — `Hephaestus/apps/api/app/routes/runs.py`
- **get_run_details()** (6 connections) — `Hephaestus/apps/api/app/routes/runs.py`
- **get_run_trace()** (6 connections) — `Hephaestus/apps/api/app/routes/runs.py`
- **get_run_cost()** (5 connections) — `Hephaestus/apps/api/app/routes/runs.py`
- **get_run_output()** (5 connections) — `Hephaestus/apps/api/app/routes/runs.py`
- **get_run_status()** (5 connections) — `Hephaestus/apps/api/app/routes/runs.py`
- **post** (5 connections)
- *... and 23 more nodes in this community*

## Relationships

- [Fleet & Run Access](Fleet_&_Run_Access.md) (20 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (12 shared connections)
- [Hephaestus API Routes](Hephaestus_API_Routes.md) (10 shared connections)
- [Observability & Tracing](Observability_&_Tracing.md) (9 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (5 shared connections)
- [Quota & Retention Tests](Quota_&_Retention_Tests.md) (5 shared connections)
- [Graph Routes](Graph_Routes.md) (3 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (3 shared connections)
- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (2 shared connections)
- [Auth Routes](Auth_Routes.md) (2 shared connections)
- [Database Models](Database_Models.md) (2 shared connections)
- [Internal Worker API](Internal_Worker_API.md) (2 shared connections)

## Source Files

- `Hephaestus/apps/api/app/routes/runs.py`
- `Hephaestus/apps/api/app/services/audit.py`
- `Hephaestus/apps/api/app/services/events.py`
- `Hephaestus/apps/api/app/services/runs.py`

## Audit Trail

- EXTRACTED: 185 (96%)
- INFERRED: 8 (4%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*