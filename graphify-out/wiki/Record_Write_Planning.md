# Record Write Planning

> 29 nodes · cohesion 0.13

## Key Concepts

- **data_writes.py** (54 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **write_changes()** (17 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **plan()** (11 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **Any** (11 connections)
- **apply()** (10 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **check_expected()** (8 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **validate_writable()** (8 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **_masked()** (7 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **_run_for()** (7 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **_write_duckdb()** (7 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **_approval()** (6 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **_write_engine()** (6 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **Session** (5 connections)
- **_rule()** (5 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **_mark()** (4 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **_same()** (4 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **_tables()** (4 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **real()** (4 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **_dq()** (3 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **Engine** (1 connections)
- **URL** (1 connections)
- **#10 Update records - changing a company's own database, safely. Works the same…** (1 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **Current vs new values per record; nothing is changed. Problems (unknown column,…** (1 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **The latest human approval recorded in this run (Human Approval block).** (1 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **The approver saw a preview: the records must still look like it (else nothing…** (1 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- *... and 4 more nodes in this community*

## Relationships

- [Company Database Connections](Company_Database_Connections.md) (29 shared connections)
- [Action Approvals & Retention](Action_Approvals_&_Retention.md) (10 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (9 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (5 shared connections)
- [Managed Data Stores](Managed_Data_Stores.md) (4 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (3 shared connections)
- [Ontology Action Tests](Ontology_Action_Tests.md) (3 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (3 shared connections)
- [Data Source Routes](Data_Source_Routes.md) (3 shared connections)
- [Hash-Chained Audit Log](Hash-Chained_Audit_Log.md) (2 shared connections)
- [Workspace Authorization](Workspace_Authorization.md) (2 shared connections)
- [Auth Sessions & Tokens](Auth_Sessions_&_Tokens.md) (2 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/data_writes.py`

## Audit Trail

- EXTRACTED: 124 (90%)
- INFERRED: 14 (10%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*