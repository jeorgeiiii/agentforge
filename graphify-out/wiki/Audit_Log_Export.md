# Audit Log Export

> 35 nodes · cohesion 0.09

## Key Concepts

- **list_audit_events()** (13 connections) — `Hephaestus/apps/api/app/services/audit.py`
- **verify_audit_chain()** (11 connections) — `Hephaestus/apps/api/app/services/audit.py`
- **Any** (10 connections)
- **access_report_csv()** (9 connections) — `Hephaestus/apps/api/app/routes/audit.py`
- **workspace_audit()** (9 connections) — `Hephaestus/apps/api/app/routes/audit.py`
- **my_audit()** (8 connections) — `Hephaestus/apps/api/app/routes/audit.py`
- **prune_audit_chain()** (8 connections) — `Hephaestus/apps/api/app/services/audit.py`
- **scrub()** (8 connections) — `Hephaestus/apps/api/app/services/audit.py`
- **export_workspace_audit()** (7 connections) — `Hephaestus/apps/api/app/routes/audit.py`
- **compute_hash()** (7 connections) — `Hephaestus/apps/api/app/services/audit.py`
- **get** (6 connections)
- **Session** (6 connections)
- **verify_global_audit()** (5 connections) — `Hephaestus/apps/api/app/routes/audit.py`
- **verify_workspace_audit()** (5 connections) — `Hephaestus/apps/api/app/routes/audit.py`
- **event_to_dict()** (5 connections) — `Hephaestus/apps/api/app/services/audit.py`
- **Session** (5 connections)
- **_filters()** (4 connections) — `Hephaestus/apps/api/app/routes/audit.py`
- **datetime** (4 connections)
- **_canonical()** (4 connections) — `Hephaestus/apps/api/app/services/audit.py`
- **_hash_fields()** (4 connections) — `Hephaestus/apps/api/app/services/audit.py`
- **_query()** (4 connections) — `Hephaestus/apps/api/app/services/audit.py`
- **_chain_for()** (3 connections) — `Hephaestus/apps/api/app/services/audit.py`
- **datetime** (3 connections)
- **_sensitive()** (3 connections) — `Hephaestus/apps/api/app/services/audit.py`
- **Response** (2 connections)
- *... and 10 more nodes in this community*

## Relationships

- [API Auth Dependencies](API_Auth_Dependencies.md) (20 shared connections)
- [Hash-Chained Audit Log](Hash-Chained_Audit_Log.md) (8 shared connections)
- [Action Approvals & Retention](Action_Approvals_&_Retention.md) (7 shared connections)
- [Auth Routes](Auth_Routes.md) (3 shared connections)
- [HIPAA Access Reports](HIPAA_Access_Reports.md) (2 shared connections)
- [Tasks & Follow-ups](Tasks_&_Follow-ups.md) (2 shared connections)
- [Database Models](Database_Models.md) (2 shared connections)
- [HIPAA Access Report Builder](HIPAA_Access_Report_Builder.md) (1 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (1 shared connections)
- [File Storage & Downloads](File_Storage_&_Downloads.md) (1 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (1 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/routes/audit.py`
- `Hephaestus/apps/api/app/services/audit.py`

## Audit Trail

- EXTRACTED: 98 (92%)
- INFERRED: 9 (8%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*