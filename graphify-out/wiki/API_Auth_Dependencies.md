# API Auth Dependencies

> 91 nodes · cohesion 0.06

## Key Concepts

- **typing** (127 connections)
- **app/main.py** (79 connections) — `Hephaestus/apps/api/app/main.py`
- **common.py** (79 connections) — `Hephaestus/apps/api/app/services/common.py`
- **sqlalchemy_orm** (70 connections)
- **services/audit.py** (69 connections) — `Hephaestus/apps/api/app/services/audit.py`
- **services/__init__.py** (51 connections) — `Hephaestus/apps/api/app/services/__init__.py`
- **permissions.py** (48 connections) — `Hephaestus/apps/api/app/services/permissions.py`
- **deps.py** (45 connections) — `Hephaestus/apps/api/app/deps.py`
- **FastAPI** (34 connections)
- **routes/files.py** (33 connections) — `Hephaestus/apps/api/app/routes/files.py`
- **get_db()** (28 connections) — `Hephaestus/apps/api/app/deps.py`
- **routes/sso.py** (27 connections) — `Hephaestus/apps/api/app/routes/sso.py`
- **current_user_id()** (25 connections) — `Hephaestus/apps/api/app/deps.py`
- **rate_limiter.py** (25 connections) — `Hephaestus/apps/api/app/rate_limiter.py`
- **platform.py** (25 connections) — `Hephaestus/apps/api/app/routes/platform.py`
- **node_types.py** (23 connections) — `Hephaestus/apps/api/app/routes/node_types.py`
- **routes/consent.py** (22 connections) — `Hephaestus/apps/api/app/routes/consent.py`
- **messages.py** (22 connections) — `Hephaestus/apps/api/app/routes/messages.py`
- **routes/retention.py** (21 connections) — `Hephaestus/apps/api/app/routes/retention.py`
- **routes/audit.py** (20 connections) — `Hephaestus/apps/api/app/routes/audit.py`
- **tests.py** (20 connections) — `Hephaestus/apps/api/app/routes/tests.py`
- **routes/tasks.py** (19 connections) — `Hephaestus/apps/api/app/routes/tasks.py`
- **routes/memory.py** (17 connections) — `Hephaestus/apps/api/app/routes/memory.py`
- **public_triggers.py** (17 connections) — `Hephaestus/apps/api/app/routes/public_triggers.py`
- **usage.py** (15 connections) — `Hephaestus/apps/api/app/routes/usage.py`
- *... and 66 more nodes in this community*

## Relationships

- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (33 shared connections)
- [Auth Routes](Auth_Routes.md) (28 shared connections)
- [Workspace Settings & GDPR](Workspace_Settings_&_GDPR.md) (26 shared connections)
- [Action Approvals & Retention](Action_Approvals_&_Retention.md) (23 shared connections)
- [Audit Log Export](Audit_Log_Export.md) (20 shared connections)
- [File Storage & Downloads](File_Storage_&_Downloads.md) (18 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (17 shared connections)
- [Product Modules Admin](Product_Modules_Admin.md) (17 shared connections)
- [Hephaestus API Routes](Hephaestus_API_Routes.md) (16 shared connections)
- [Credentials & OAuth Routes](Credentials_&_OAuth_Routes.md) (15 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (15 shared connections)
- [Request Context & Error Handlers](Request_Context_&_Error_Handlers.md) (14 shared connections)

## Source Files

- `Hephaestus/apps/api/app/deps.py`
- `Hephaestus/apps/api/app/main.py`
- `Hephaestus/apps/api/app/rate_limiter.py`
- `Hephaestus/apps/api/app/routes/actions.py`
- `Hephaestus/apps/api/app/routes/audit.py`
- `Hephaestus/apps/api/app/routes/consent.py`
- `Hephaestus/apps/api/app/routes/files.py`
- `Hephaestus/apps/api/app/routes/memory.py`
- `Hephaestus/apps/api/app/routes/messages.py`
- `Hephaestus/apps/api/app/routes/node_types.py`
- `Hephaestus/apps/api/app/routes/platform.py`
- `Hephaestus/apps/api/app/routes/public_triggers.py`
- `Hephaestus/apps/api/app/routes/retention.py`
- `Hephaestus/apps/api/app/routes/sso.py`
- `Hephaestus/apps/api/app/routes/tasks.py`
- `Hephaestus/apps/api/app/routes/tests.py`
- `Hephaestus/apps/api/app/routes/usage.py`
- `Hephaestus/apps/api/app/services/__init__.py`
- `Hephaestus/apps/api/app/services/audit.py`
- `Hephaestus/apps/api/app/services/common.py`

## Audit Trail

- EXTRACTED: 922 (99%)
- INFERRED: 7 (1%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*