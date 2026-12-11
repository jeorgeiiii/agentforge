# Memory Session Routes

> 10 nodes · cohesion 0.24

## Key Concepts

- **clear_all_sessions()** (8 connections) — `Hephaestus/apps/api/app/routes/memory.py`
- **clear_session()** (8 connections) — `Hephaestus/apps/api/app/routes/memory.py`
- **list_sessions()** (5 connections) — `Hephaestus/apps/api/app/routes/memory.py`
- **get_session()** (4 connections) — `Hephaestus/apps/api/app/routes/memory.py`
- **Session** (4 connections)
- **get** (2 connections)
- **Request** (2 connections)
- **Conversations the graph's agents remember: agent, session id, message count,…** (1 connections) — `Hephaestus/apps/api/app/routes/memory.py`
- **Clear memory' for one conversation.** (1 connections) — `Hephaestus/apps/api/app/routes/memory.py`
- **Forget every conversation of this graph.** (1 connections) — `Hephaestus/apps/api/app/routes/memory.py`

## Relationships

- [Chat Memory Service](Chat_Memory_Service.md) (4 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (4 shared connections)
- [Auth Routes](Auth_Routes.md) (2 shared connections)
- [Workspace Settings & GDPR](Workspace_Settings_&_GDPR.md) (2 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (2 shared connections)

## Source Files

- `Hephaestus/apps/api/app/routes/memory.py`

## Audit Trail

- EXTRACTED: 23 (92%)
- INFERRED: 2 (8%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*