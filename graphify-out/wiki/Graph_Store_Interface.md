# Graph Store Interface

> 17 nodes · cohesion 0.12

## Key Concepts

- **GraphStore** (14 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.neighbours()** (4 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **Direction** (3 connections)
- **test_links_across_databases()** (3 connections) — `Hephaestus/apps/api/tests/test_graph_sync.py`
- **test_publish_syncs_nodes_edges_and_vectors()** (3 connections) — `Hephaestus/apps/api/tests/test_graph_sync.py`
- **.neighbours()** (2 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.upsert_nodes()** (2 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.delete_link()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.delete_nodes()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.delete_source()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.delete_workspace()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.healthy()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.node_hashes()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.replace_edges()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.similar()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **parametrize** (1 connections)
- **Protocol** (1 connections)

## Relationships

- [HelixDB Graph Sync](HelixDB_Graph_Sync.md) (4 shared connections)
- [HelixDB Graph Sync Tests](HelixDB_Graph_Sync_Tests.md) (2 shared connections)
- [HelixDB HTTP Client](HelixDB_HTTP_Client.md) (1 shared connections)
- [HelixDB Store Tests](HelixDB_Store_Tests.md) (1 shared connections)
- [In-Memory Graph Store](In-Memory_Graph_Store.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/helix.py`
- `Hephaestus/apps/api/tests/test_graph_sync.py`

## Audit Trail

- EXTRACTED: 23 (92%)
- INFERRED: 2 (8%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*