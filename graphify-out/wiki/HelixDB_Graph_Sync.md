# HelixDB Graph Sync

> 39 nodes · cohesion 0.10

## Key Concepts

- **graph_sync.py** (53 connections) — `Hephaestus/apps/api/app/services/graph_sync.py`
- **helix.py** (22 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **sync_workspace()** (20 connections) — `Hephaestus/apps/api/app/services/graph_sync.py`
- **get_store()** (20 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **logging** (14 connections)
- **require_store()** (12 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **stale_types()** (10 connections) — `Hephaestus/apps/api/app/services/graph_sync.py`
- **status()** (9 connections) — `Hephaestus/apps/api/app/services/graph_sync.py`
- **GraphSyncRecord** (8 connections) — `Hephaestus/apps/api/app/models.py`
- **_read_rows()** (8 connections) — `Hephaestus/apps/api/app/services/graph_sync.py`
- **Session** (7 connections)
- **safe_schedule()** (7 connections) — `Hephaestus/apps/api/app/services/graph_sync.py`
- **schedule()** (7 connections) — `Hephaestus/apps/api/app/services/graph_sync.py`
- **workspaces_to_refresh()** (7 connections) — `Hephaestus/apps/api/app/services/graph_sync.py`
- **GraphUnavailable** (7 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **_graph_loop()** (6 connections) — `Hephaestus/apps/api/app/main.py`
- **mask_print()** (6 connections) — `Hephaestus/apps/api/app/services/graph_sync.py`
- **Any** (6 connections)
- **forget_workspace()** (5 connections) — `Hephaestus/apps/api/app/services/graph_sync.py`
- **_nodes()** (5 connections) — `Hephaestus/apps/api/app/services/graph_sync.py`
- **_record()** (4 connections) — `Hephaestus/apps/api/app/services/graph_sync.py`
- **_work()** (4 connections) — `Hephaestus/apps/api/app/services/graph_sync.py`
- **test_memory_url_gives_one_shared_store()** (4 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **test_off_means_none_and_require_raises()** (4 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **_embed()** (3 connections) — `Hephaestus/apps/api/app/services/graph_sync.py`
- *... and 14 more nodes in this community*

## Relationships

- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (23 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (11 shared connections)
- [Ontology Service](Ontology_Service.md) (9 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (8 shared connections)
- [Company Database Connections](Company_Database_Connections.md) (7 shared connections)
- [HelixDB Store Tests](HelixDB_Store_Tests.md) (7 shared connections)
- [Ontology Routes](Ontology_Routes.md) (7 shared connections)
- [HelixDB Graph Sync Tests](HelixDB_Graph_Sync_Tests.md) (6 shared connections)
- [Workspace Usage & Limits](Workspace_Usage_&_Limits.md) (4 shared connections)
- [Graph Store Interface](Graph_Store_Interface.md) (4 shared connections)
- [Database Models](Database_Models.md) (3 shared connections)
- [Action Approvals & Retention](Action_Approvals_&_Retention.md) (3 shared connections)

## Source Files

- `Hephaestus/apps/api/app/main.py`
- `Hephaestus/apps/api/app/models.py`
- `Hephaestus/apps/api/app/services/graph_sync.py`
- `Hephaestus/apps/api/app/services/helix.py`
- `Hephaestus/apps/api/tests/test_helix.py`
- `Hephaestus/demo/tests/test_client.py`

## Audit Trail

- EXTRACTED: 188 (94%)
- INFERRED: 13 (6%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*