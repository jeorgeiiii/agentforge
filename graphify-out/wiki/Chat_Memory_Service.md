# Chat Memory Service

> 31 nodes · cohesion 0.17

## Key Concepts

- **services/memory.py** (32 connections) — `Hephaestus/apps/api/app/services/memory.py`
- **ChatMessageRecord** (18 connections) — `Hephaestus/apps/api/app/models.py`
- **MemorySessionRecord** (15 connections) — `Hephaestus/apps/api/app/models.py`
- **_graph()** (11 connections) — `Hephaestus/apps/api/app/services/memory.py`
- **save_summary()** (10 connections) — `Hephaestus/apps/api/app/services/memory.py`
- **_session()** (9 connections) — `Hephaestus/apps/api/app/services/memory.py`
- **_key()** (8 connections) — `Hephaestus/apps/api/app/routes/messages.py`
- **append_memory()** (8 connections) — `Hephaestus/apps/api/app/services/memory.py`
- **load_memory()** (8 connections) — `Hephaestus/apps/api/app/services/memory.py`
- **clear_memory()** (7 connections) — `Hephaestus/apps/api/app/services/memory.py`
- **Session** (7 connections)
- **_touch_session()** (7 connections) — `Hephaestus/apps/api/app/services/memory.py`
- **save_chat_message()** (6 connections) — `Hephaestus/apps/api/app/routes/messages.py`
- **_check_key()** (6 connections) — `Hephaestus/apps/api/app/services/memory.py`
- **clear_all_sessions()** (6 connections) — `Hephaestus/apps/api/app/services/memory.py`
- **get_session()** (6 connections) — `Hephaestus/apps/api/app/services/memory.py`
- **list_sessions()** (6 connections) — `Hephaestus/apps/api/app/services/memory.py`
- **Any** (6 connections)
- **clear_chat_history()** (5 connections) — `Hephaestus/apps/api/app/routes/messages.py`
- **get_chat_history()** (5 connections) — `Hephaestus/apps/api/app/routes/messages.py`
- **clear_session()** (5 connections) — `Hephaestus/apps/api/app/services/memory.py`
- **_latest_summary()** (5 connections) — `Hephaestus/apps/api/app/services/memory.py`
- **Session** (4 connections)
- **count_messages()** (3 connections) — `Hephaestus/apps/api/app/services/memory.py`
- **Cluster 12 - index of agent conversations (the memory key itself is an opaque…** (1 connections) — `Hephaestus/apps/api/app/models.py`
- *... and 6 more nodes in this community*

## Relationships

- [Fleet & Run Access](Fleet_&_Run_Access.md) (11 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (9 shared connections)
- [Action Approvals & Retention](Action_Approvals_&_Retention.md) (6 shared connections)
- [Database Models](Database_Models.md) (5 shared connections)
- [Workspace Authorization](Workspace_Authorization.md) (5 shared connections)
- [Internal Worker API](Internal_Worker_API.md) (4 shared connections)
- [Memory Session Routes](Memory_Session_Routes.md) (4 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (3 shared connections)
- [Account Management Tests](Account_Management_Tests.md) (2 shared connections)
- [Quota & Retention Tests](Quota_&_Retention_Tests.md) (2 shared connections)
- [Auth Sessions & Tokens](Auth_Sessions_&_Tokens.md) (2 shared connections)
- [Workspace Settings & GDPR](Workspace_Settings_&_GDPR.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/models.py`
- `Hephaestus/apps/api/app/routes/messages.py`
- `Hephaestus/apps/api/app/services/memory.py`

## Audit Trail

- EXTRACTED: 113 (85%)
- INFERRED: 20 (15%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*