# Workspace Usage & Limits

> 41 nodes · cohesion 0.09

## Key Concepts

- **WorkspaceRecord** (63 connections) — `Hephaestus/apps/api/app/models.py`
- **quotas.py** (31 connections) — `Hephaestus/apps/api/app/services/quotas.py`
- **ai_usage.py** (18 connections) — `Hephaestus/apps/api/app/services/ai_usage.py`
- **_tokens_since()** (11 connections) — `Hephaestus/apps/api/app/services/quotas.py`
- **check_llm_quota()** (10 connections) — `Hephaestus/apps/api/app/services/quotas.py`
- **check_run_quota()** (10 connections) — `Hephaestus/apps/api/app/services/quotas.py`
- **check_quota()** (9 connections) — `Hephaestus/apps/api/app/services/ai_usage.py`
- **effective_limits()** (9 connections) — `Hephaestus/apps/api/app/services/quotas.py`
- **set_workspace_limits()** (9 connections) — `Hephaestus/apps/api/app/services/quotas.py`
- **get_limits_status()** (8 connections) — `Hephaestus/apps/api/app/services/quotas.py`
- **usage()** (8 connections) — `Hephaestus/apps/api/app/services/quotas.py`
- **.__init__()** (7 connections) — `Hephaestus/apps/api/app/services/common.py`
- **set_limits()** (6 connections) — `Hephaestus/apps/api/app/routes/usage.py`
- **usage_summary()** (6 connections) — `Hephaestus/apps/api/app/routes/usage.py`
- **tokens_since()** (6 connections) — `Hephaestus/apps/api/app/services/ai_usage.py`
- **Session** (6 connections)
- **workspace_limits()** (5 connections) — `Hephaestus/apps/api/app/routes/usage.py`
- **_graph_ids()** (4 connections) — `Hephaestus/apps/api/app/services/quotas.py`
- **QuotaExceeded** (4 connections) — `Hephaestus/apps/api/app/services/quotas.py`
- **Session** (3 connections)
- **Session** (3 connections)
- **Any** (3 connections)
- **datetime** (2 connections)
- **get** (2 connections)
- **.__init__()** (2 connections) — `Hephaestus/apps/api/app/services/common.py`
- *... and 16 more nodes in this community*

## Relationships

- [Fleet & Run Access](Fleet_&_Run_Access.md) (17 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (13 shared connections)
- [Workspace Authorization](Workspace_Authorization.md) (11 shared connections)
- [Action Approvals & Retention](Action_Approvals_&_Retention.md) (10 shared connections)
- [Email & Invitations](Email_&_Invitations.md) (7 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (7 shared connections)
- [Database Models](Database_Models.md) (6 shared connections)
- [Auth Sessions & Tokens](Auth_Sessions_&_Tokens.md) (5 shared connections)
- [HelixDB Graph Sync](HelixDB_Graph_Sync.md) (4 shared connections)
- [Quota & Retention Tests](Quota_&_Retention_Tests.md) (4 shared connections)
- [SSO Connections & Domains](SSO_Connections_&_Domains.md) (3 shared connections)
- [Core API Tests](Core_API_Tests.md) (3 shared connections)

## Source Files

- `Hephaestus/apps/api/app/models.py`
- `Hephaestus/apps/api/app/routes/usage.py`
- `Hephaestus/apps/api/app/services/ai_usage.py`
- `Hephaestus/apps/api/app/services/common.py`
- `Hephaestus/apps/api/app/services/helix.py`
- `Hephaestus/apps/api/app/services/objects.py`
- `Hephaestus/apps/api/app/services/quotas.py`

## Audit Trail

- EXTRACTED: 143 (74%)
- INFERRED: 50 (26%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*