# Internal Worker API

> 30 nodes · cohesion 0.14

## Key Concepts

- **internal.py** (40 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **Session** (14 connections)
- **router_prepare()** (11 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **file_store()** (10 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **post** (8 connections)
- **access_log()** (7 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **events_append()** (7 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **file_bytes()** (7 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **memory_append()** (6 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **memory_summary()** (6 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **Any** (6 connections)
- **router_candidates()** (6 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **checkpoint()** (5 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **llm_quota()** (5 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **memory_load()** (5 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **get** (5 connections)
- **_routing_run()** (5 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **fire()** (4 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **Request** (2 connections)
- **Endpoints only the worker calls (guarded by X-Internal-Token).** (1 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **A workflow read sensitive data from an outside system (e.g. an EHR over FHIR):…** (1 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **The fixed list the routing run may pick from (its own workspace, published, not…** (1 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **Body {graph_id, input, depth, tags, confidence, reason}. Re-checks the pick…** (1 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **Events-only delivery (agents flush these live; sub-agents tag them with their…** (1 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **Worker asks before each LLM call: may this run spend more tokens right now?** (1 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- *... and 5 more nodes in this community*

## Relationships

- [API Auth Dependencies](API_Auth_Dependencies.md) (9 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (6 shared connections)
- [File Storage & Downloads](File_Storage_&_Downloads.md) (6 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (5 shared connections)
- [Credentials & OAuth Routes](Credentials_&_OAuth_Routes.md) (4 shared connections)
- [Chat Memory Service](Chat_Memory_Service.md) (4 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (3 shared connections)
- [Auth Routes](Auth_Routes.md) (3 shared connections)
- [Agent Registry Cards](Agent_Registry_Cards.md) (3 shared connections)
- [Workspace Authorization](Workspace_Authorization.md) (2 shared connections)
- [Run Routes](Run_Routes.md) (2 shared connections)
- [Workspace Usage & Limits](Workspace_Usage_&_Limits.md) (2 shared connections)

## Source Files

- `Hephaestus/apps/api/app/routes/internal.py`

## Audit Trail

- EXTRACTED: 111 (100%)
- INFERRED: 0 (0%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*