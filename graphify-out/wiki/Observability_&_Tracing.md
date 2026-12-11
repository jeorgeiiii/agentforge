# Observability & Tracing

> 27 nodes · cohesion 0.16

## Key Concepts

- **observability.py** (45 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **get_usage_summary()** (14 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **build_otlp_trace()** (12 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **export_trace()** (11 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **get_run_details()** (10 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **get_run_cost()** (9 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **Any** (9 connections)
- **Session** (8 connections)
- **retry_run()** (8 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **retry_checkpoint()** (7 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **_events()** (6 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **datetime** (5 connections)
- **_duration_ms()** (4 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **_nanos()** (4 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **_attrs()** (3 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **_empty_bucket()** (3 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **_first_output()** (3 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **_hex_id()** (3 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **_otlp_headers()** (3 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **Cluster 11 part 2 - run history queries, cost/usage reporting, retry,…** (1 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **Everything the run inspector needs in one call.** (1 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **Runs, tokens and cost aggregated by day / graph / model / trigger, over the…** (1 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **The failed run's saved state, cleaned so a new run can resume from it.…** (1 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **Start a new run of the SAME graph version that skips everything the old run…** (1 connections) — `Hephaestus/apps/api/app/services/observability.py`
- **The run as an OpenTelemetry trace (OTLP/HTTP JSON), using the GenAI semantic…** (1 connections) — `Hephaestus/apps/api/app/services/observability.py`
- *... and 2 more nodes in this community*

## Relationships

- [Fleet & Run Access](Fleet_&_Run_Access.md) (14 shared connections)
- [Run Routes](Run_Routes.md) (9 shared connections)
- [Action Approvals & Retention](Action_Approvals_&_Retention.md) (5 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (5 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (4 shared connections)
- [Quota & Retention Tests](Quota_&_Retention_Tests.md) (4 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (4 shared connections)
- [Graph Versions & Sharing](Graph_Versions_&_Sharing.md) (3 shared connections)
- [File Storage & Downloads](File_Storage_&_Downloads.md) (2 shared connections)
- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (2 shared connections)
- [Workspace Authorization](Workspace_Authorization.md) (2 shared connections)
- [Request Context & Error Handlers](Request_Context_&_Error_Handlers.md) (2 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/observability.py`

## Audit Trail

- EXTRACTED: 109 (92%)
- INFERRED: 10 (8%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*