# Action Approvals & Retention

> 88 nodes · cohesion 0.06

## Key Concepts

- **services/retention.py** (70 connections) — `Hephaestus/apps/api/app/services/retention.py`
- **services/actions.py** (50 connections) — `Hephaestus/apps/api/app/services/actions.py`
- **run_retention()** (29 connections) — `Hephaestus/apps/api/app/services/retention.py`
- **purge_workspace()** (22 connections) — `Hephaestus/apps/api/app/services/retention.py`
- **record_audit_event()** (21 connections) — `Hephaestus/apps/api/app/services/audit.py`
- **as_utc()** (21 connections) — `Hephaestus/apps/api/app/services/common.py`
- **approve()** (19 connections) — `Hephaestus/apps/api/app/services/actions.py`
- **Session** (17 connections)
- **ActionRequestRecord** (15 connections) — `Hephaestus/apps/api/app/models.py`
- **delete_user_data()** (15 connections) — `Hephaestus/apps/api/app/services/retention.py`
- **proposal_for()** (14 connections) — `Hephaestus/apps/api/app/services/actions.py`
- **run()** (14 connections) — `Hephaestus/apps/api/app/services/actions.py`
- **delete_files_where()** (13 connections) — `Hephaestus/apps/api/app/services/files.py`
- **Any** (12 connections)
- **compact_old_runs()** (12 connections) — `Hephaestus/apps/api/app/services/retention.py`
- **_hard_delete_graph()** (12 connections) — `Hephaestus/apps/api/app/services/retention.py`
- **Session** (11 connections)
- **reject()** (11 connections) — `Hephaestus/apps/api/app/services/actions.py`
- **delete_old_runs()** (11 connections) — `Hephaestus/apps/api/app/services/retention.py`
- **effective_policy()** (11 connections) — `Hephaestus/apps/api/app/services/retention.py`
- **cleanup_memory()** (10 connections) — `Hephaestus/apps/api/app/services/retention.py`
- **purge_deleted_stores()** (10 connections) — `Hephaestus/apps/api/app/services/retention.py`
- **datetime** (10 connections)
- **set_workspace_retention()** (10 connections) — `Hephaestus/apps/api/app/services/retention.py`
- **_audit()** (9 connections) — `Hephaestus/apps/api/app/services/actions.py`
- *... and 63 more nodes in this community*

## Relationships

- [API Auth Dependencies](API_Auth_Dependencies.md) (23 shared connections)
- [Auth Sessions & Tokens](Auth_Sessions_&_Tokens.md) (21 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (19 shared connections)
- [Database Models](Database_Models.md) (11 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (11 shared connections)
- [File Storage & Downloads](File_Storage_&_Downloads.md) (11 shared connections)
- [Record Write Planning](Record_Write_Planning.md) (10 shared connections)
- [Tasks & Follow-ups](Tasks_&_Follow-ups.md) (10 shared connections)
- [Workspace Usage & Limits](Workspace_Usage_&_Limits.md) (10 shared connections)
- [Workspace Settings & GDPR](Workspace_Settings_&_GDPR.md) (9 shared connections)
- [Company Database Connections](Company_Database_Connections.md) (8 shared connections)
- [Audit Log Export](Audit_Log_Export.md) (7 shared connections)

## Source Files

- `Hephaestus/apps/api/app/models.py`
- `Hephaestus/apps/api/app/routes/actions.py`
- `Hephaestus/apps/api/app/routes/retention.py`
- `Hephaestus/apps/api/app/services/actions.py`
- `Hephaestus/apps/api/app/services/audit.py`
- `Hephaestus/apps/api/app/services/common.py`
- `Hephaestus/apps/api/app/services/data_stores.py`
- `Hephaestus/apps/api/app/services/files.py`
- `Hephaestus/apps/api/app/services/observability.py`
- `Hephaestus/apps/api/app/services/retention.py`
- `Hephaestus/apps/api/tests/test_actions.py`

## Audit Trail

- EXTRACTED: 400 (87%)
- INFERRED: 61 (13%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*